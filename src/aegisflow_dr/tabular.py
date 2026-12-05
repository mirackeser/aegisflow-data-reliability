# SPDX-License-Identifier: Apache-2.0
"""Bring a table file people actually have to the engine's CSV: UTF-8, comma separated, dot decimals.

Accepted input, recognised by content rather than by file name:

* text tables (``.csv``, ``.txt``, ``.tsv``) separated by commas, semicolons or tabs, in UTF-8 or in the Windows Turkish
  code page (cp1254) that spreadsheet programs use when they save "CSV" on a Turkish system;
* Excel workbooks (``.xlsx``): the first worksheet, read with the standard library only.

Decimal commas (``12,5`` or ``1.234,5``) become dots column by column, and only when every filled cell of that column is
such a number, so a text column is never touched. Excel dates and times become ISO 8601 text. Nothing else is changed:
the result is still checked by the engine's strict CSV reader, which gives the final word on the table.

The reader is bounded: the workbook, every part it reads and the table it builds have fixed limits, and XML with a
document type declaration is refused before it is parsed, so entity expansion is never attempted.
"""
import csv
from datetime import datetime, timedelta
from decimal import Decimal
import io
import lzma
import posixpath
import re
import zipfile
import zlib
from xml.etree import ElementTree

from .pipeline import InputRejected
from .profiling import MAX_BYTES, MAX_COLUMNS, MAX_ROWS

MAX_INPUT_BYTES = 5_000_000
MAX_XML_BYTES = 30_000_000
NOT_A_WORKBOOK = "The file is not a valid .xlsx workbook"
# What the standard library raises for a damaged or unusual archive while opening it or reading a part: a bad CRC or
# header (BadZipFile), damaged deflate, bzip2 or LZMA data (zlib.error, OSError, LZMAError), an encrypted entry
# (RuntimeError), an unknown compression method (NotImplementedError), a directory offset past the data or a name
# that is not UTF-8 (ValueError). Each is found by fuzzing and means the same thing: not a readable workbook.
ARCHIVE_ERRORS = (zipfile.BadZipFile, zlib.error, OSError, lzma.LZMAError, RuntimeError, NotImplementedError, ValueError)
SAMPLE_LINES = 20
DELIMITERS = (";", "\t", ",")
MAIN = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
PKG_REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"
# Built-in Excel number formats that show a date, a time, or both (ECMA-376 part 1, 18.8.30).
BUILTIN_DATE = {14: "date", 15: "date", 16: "date", 17: "date", 18: "time", 19: "time", 20: "time", 21: "time",
                22: "datetime", 45: "time", 46: "time", 47: "time"}
COMMA_NUMBER = re.compile(r"[+-]?(?:\d+|\d{1,3}(?:\.\d{3})+)(?:,\d+)?")
PLAIN_NUMBER = re.compile(r"[+-]?\d+(?:\.\d+)?")
CELL_REF = re.compile(r"([A-Z]{1,3})(\d+)")


def normalize(payload):
    """Return ``{"csv": bytes, "format", "delimiter", "encoding", "sheet", "decimal_comma", "rows", "columns"}``."""
    if type(payload) is not bytes or not payload:
        raise InputRejected("The file is empty")
    if len(payload) > MAX_INPUT_BYTES:
        raise InputRejected("The file exceeds the %d-byte limit" % MAX_INPUT_BYTES)
    if payload.startswith(b"\xd0\xcf\x11\xe0"):
        raise InputRejected("Old .xls workbooks are not supported; save the sheet as .xlsx or CSV")
    if payload.startswith(b"PK\x03\x04"):
        rows, sheet = _workbook_rows(payload)
        meta = {"format": "xlsx", "delimiter": None, "encoding": None, "sheet": sheet}
    else:
        text, encoding = _decode(payload)
        delimiter = _delimiter(text)
        rows = _text_rows(text, delimiter)
        meta = {"format": "text", "delimiter": delimiter, "encoding": encoding, "sheet": None}
    rows = _trim(rows)
    if len(rows) < 2:
        raise InputRejected("The table needs a header row and at least one data row")
    if len(rows) > MAX_ROWS + 1:
        raise InputRejected("The table exceeds %d data records" % MAX_ROWS)
    if len(rows[0]) > MAX_COLUMNS:
        raise InputRejected("The table exceeds %d columns" % MAX_COLUMNS)
    converted = _decimal_commas(rows)
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows(rows)
    body = out.getvalue().encode("utf-8")
    if len(body) > MAX_BYTES:
        raise InputRejected("The converted table exceeds the %d-byte limit" % MAX_BYTES)
    return {"csv": body, **meta, "decimal_comma": converted, "rows": len(rows) - 1, "columns": len(rows[0])}


# ---------- text tables ----------
def _decode(payload):
    try:
        return payload.decode("utf-8-sig"), "utf-8"
    except UnicodeDecodeError:
        pass
    try:
        return payload.decode("cp1254"), "cp1254"
    except UnicodeDecodeError as error:
        raise InputRejected("The text encoding is not recognised; save the file as UTF-8 CSV") from error


def _delimiter(text):
    """The separator that splits the first lines into the most fields, the same number on every sampled line."""
    sample = "\n".join(text.splitlines()[:SAMPLE_LINES])
    best, width = ",", 1
    for candidate in DELIMITERS:
        rows = [row for row in csv.reader(io.StringIO(sample, newline=""), delimiter=candidate) if row]
        if len({len(row) for row in rows}) == 1 and len(rows[0]) > width:
            best, width = candidate, len(rows[0])
    return best


def _text_rows(text, delimiter):
    if "\x00" in text:
        raise InputRejected("NUL characters are not supported")
    try:
        return [row for row in csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True)]
    except csv.Error as error:
        raise InputRejected("The table could not be read: %s" % error) from error


def _trim(rows):
    """Drop rows with no filled cell, then trailing columns that are empty in every row (spreadsheet leftovers)."""
    rows = [row for row in rows if any(cell.strip() for cell in row)]
    width = max((len(row) for row in rows), default=0)
    while width and all(len(row) < width or not row[width - 1].strip() for row in rows):
        width -= 1
    return [(row + [""] * width)[:width] for row in rows]


def _decimal_commas(rows):
    """Turn ``12,5`` and ``1.234,5`` into ``12.5`` and ``1234.5`` in columns made only of such numbers; return their names."""
    header, body, converted = rows[0], rows[1:], []
    for index, name in enumerate(header):
        filled = [row[index].strip() for row in body if row[index].strip()]
        if not filled or not any("," in v for v in filled) or not all(COMMA_NUMBER.fullmatch(v) for v in filled):
            continue
        for row in body:
            value = row[index].strip()
            row[index] = value.replace(".", "").replace(",", ".") if value else row[index]
        converted.append(name.strip())
    return converted


# ---------- Excel workbooks ----------
class _Parts:
    """Reads workbook parts inside a shared uncompressed-size budget; refuses DTDs before parsing."""

    def __init__(self, archive):
        self.archive, self.left = archive, MAX_XML_BYTES

    def xml(self, name, required=True):
        try:
            info = self.archive.getinfo(name)
        except KeyError:
            if required:
                raise InputRejected("The workbook is missing %s" % name) from None
            return None
        if info.file_size > self.left:
            raise InputRejected("The workbook is too large to read")
        try:
            data = self.archive.read(info)
        except ARCHIVE_ERRORS as error:
            raise InputRejected(NOT_A_WORKBOOK) from error
        self.left -= len(data)
        if b"<!DOCTYPE" in data.upper():
            raise InputRejected("The workbook contains a document type declaration")
        try:
            return ElementTree.fromstring(data)
        except ElementTree.ParseError as error:
            raise InputRejected("The workbook part %s is not valid XML" % name) from error


def _workbook_rows(payload):
    try:
        archive = zipfile.ZipFile(io.BytesIO(payload))
    except ARCHIVE_ERRORS as error:
        raise InputRejected(NOT_A_WORKBOOK) from error
    with archive:
        parts = _Parts(archive)
        workbook = parts.xml("xl/workbook.xml")
        sheet = workbook.find(MAIN + "sheets/" + MAIN + "sheet")
        if sheet is None:
            raise InputRejected("The workbook has no worksheet")
        properties = workbook.find(MAIN + "workbookPr")
        date1904 = properties is not None and properties.get("date1904") in ("1", "true")
        target = None
        for rel in parts.xml("xl/_rels/workbook.xml.rels").iter(PKG_REL + "Relationship"):
            if rel.get("Id") == sheet.get(REL + "id"):
                target = rel.get("Target", "")
        if not target:
            raise InputRejected("The first worksheet could not be found")
        path = target.lstrip("/") if target.startswith("/") else posixpath.normpath("xl/" + target)
        shared = _shared_strings(parts.xml("xl/sharedStrings.xml", required=False))
        styles = _date_styles(parts.xml("xl/styles.xml", required=False))
        return _sheet_rows(parts.xml(path), shared, styles, date1904), sheet.get("name")


def _text(node):
    """The visible text of a string item: its own ``t`` or its runs' ``t``, without phonetic hints (``rPh``)."""
    if node is None:
        return ""
    own = node.find(MAIN + "t")
    if own is not None:
        return own.text or ""
    return "".join(run.findtext(MAIN + "t", "") for run in node.findall(MAIN + "r"))


def _shared_strings(root):
    return [] if root is None else [_text(item) for item in root.findall(MAIN + "si")]


def _format_kind(code):
    """``date``, ``time``, ``datetime`` or None for a custom number format code."""
    bare = re.sub(r'"[^"]*"|\[[^\]]*\]|\\.', "", code).lower()
    date, time = any(c in bare for c in "yd"), any(c in bare for c in "hs")
    return "datetime" if date and time else "date" if date else "time" if time else None


def _date_styles(root):
    """Style index -> ``date``/``time``/``datetime`` for every cell style that shows a date or a time."""
    if root is None:
        return {}
    custom = {int(f.get("numFmtId", "-1")): _format_kind(f.get("formatCode", ""))
              for f in root.iter(MAIN + "numFmt")}
    xfs = root.find(MAIN + "cellXfs")
    kinds = {}
    for index, xf in enumerate([] if xfs is None else xfs.findall(MAIN + "xf")):
        number_format = int(xf.get("numFmtId", "0"))
        kind = custom.get(number_format) if number_format in custom else BUILTIN_DATE.get(number_format)
        if kind:
            kinds[index] = kind
    return kinds


def _column_index(letters):
    index = 0
    for letter in letters:
        index = index * 26 + ord(letter) - 64
    return index - 1


def _number(raw):
    """Excel's stored number as plain decimal text: ``1.5E-3`` becomes ``0.0015`` and ``2.0`` becomes ``2``."""
    if PLAIN_NUMBER.fullmatch(raw):
        return raw
    try:
        value = float(raw)
    except ValueError:
        raise InputRejected("A cell holds an unreadable number") from None
    # Exponent notation would read as text to the engine, so the shortest round-trip value is written out in full.
    return str(int(value)) if value.is_integer() and abs(value) < 1e15 else format(Decimal(repr(value)), "f")


def _serial(raw, kind, date1904):
    """An Excel date serial as ISO 8601 text (``2026-01-01T00:01:00``, ``2026-01-01`` or ``00:01:00``)."""
    try:
        days = float(raw)
    except ValueError:
        raise InputRejected("A date cell holds an unreadable value") from None
    base = datetime(1904, 1, 1) if date1904 else datetime(1899, 12, 30)
    try:
        moment = base + timedelta(milliseconds=round(days * 86_400_000))
    except OverflowError:
        raise InputRejected("A date cell is out of range") from None
    clock = moment.strftime("%H:%M:%S") + (".%03d" % (moment.microsecond // 1000) if moment.microsecond else "")
    return {"date": moment.strftime("%Y-%m-%d"), "time": clock}.get(kind, moment.strftime("%Y-%m-%d") + "T" + clock)


def _cell(cell, shared, styles, date1904):
    kind, raw = cell.get("t", "n"), cell.findtext(MAIN + "v")
    if kind == "inlineStr":
        return _text(cell.find(MAIN + "is"))
    if raw is None or kind == "e":
        return ""
    if kind == "s":
        try:
            return shared[int(raw)]
        except (ValueError, IndexError):
            raise InputRejected("A cell points at a missing shared string") from None
    if kind == "b":
        return "true" if raw == "1" else "false"
    if kind in ("str", "d"):
        return raw
    style = styles.get(int(cell.get("s", "0")))
    return _serial(raw, style, date1904) if style else _number(raw)


def _sheet_rows(root, shared, styles, date1904):
    data = root.find(MAIN + "sheetData")
    rows = {}
    for position, row in enumerate([] if data is None else data.findall(MAIN + "row")):
        number = int(row.get("r", position + 1))
        if number > MAX_ROWS + 2:
            raise InputRejected("The table exceeds %d data records" % MAX_ROWS)
        cells, column = {}, 0
        for cell in row.findall(MAIN + "c"):
            match = CELL_REF.fullmatch(cell.get("r", ""))
            column = _column_index(match.group(1)) if match else column
            if column >= MAX_COLUMNS * 4:
                raise InputRejected("The table exceeds %d columns" % MAX_COLUMNS)
            cells[column] = _cell(cell, shared, styles, date1904)
            column += 1
        if cells:
            rows[number] = cells
    width = max((max(cells) + 1 for cells in rows.values()), default=0)
    return [[rows[n].get(c, "") for c in range(width)] for n in sorted(rows)]
