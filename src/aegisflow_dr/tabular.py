# SPDX-License-Identifier: Apache-2.0
"""Bring a table file people actually have to the engine's CSV: UTF-8, comma separated, dot decimals.

Accepted input, recognised by content rather than by file name:

* text tables (``.csv``, ``.txt``, ``.tsv``) separated by commas, semicolons or tabs, in UTF-8 or in the Windows Turkish
  code page (cp1254) that spreadsheet programs use when they save "CSV" on a Turkish system;
* Excel workbooks (``.xlsx``): the first worksheet, read with the standard library only.

Decimal commas (``12,5`` or ``1.234,5``) become dots column by column, and only when the filled cells of that column are
such numbers (at least 90%, the share at which the engine calls a column numeric), so a text column is never touched.
Excel dates and times become ISO 8601 text.

The engine reads plain decimals, empty cells and ISO 8601 time stamps only. A column written another way would silently
become text, and a text column is not compared as a sensor. So these are rewritten too, and ``read_as`` lists each:

* ``numbers``: ``1.2e-05`` and more than 15 decimals, as Python and pandas write them;
* ``missing``: ``NaN``, ``null``, ``NA``, ``-`` and the like in a column of numbers, as empty cells;
* ``dates``: ``27.12.2026 14:05``, ``12/27/2026 2:05 PM``, ``2026/12/27`` and Unix seconds or milliseconds in a column
  with a time name. When day and month could be either, the order that keeps the records closest together in time is
  taken, and day first when both are equal; ``read_as`` says which;
* ``joined``: a date column followed by a time column, as one time stamp under the date column's name.

``unread`` names the columns whose cells start with a number but are still text (``23.4 C``), so the page can say that
they were not compared as sensors. The result is still checked by the engine's strict CSV reader, which gives the final
word on the table.

The reader is bounded: the workbook, every part it reads and the table it builds have fixed limits, and XML with a
document type declaration is refused before it is parsed, so entity expansion is never attempted.
"""
import csv
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
import io
import lzma
import posixpath
import re
import zipfile
import zlib
from xml.etree import ElementTree

from .pipeline import InputRejected
from .profiling import MAX_BYTES, MAX_COLUMNS, MAX_ROWS, ROLE_SHARE, kind_of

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
# Any way a program writes a finite number.
ANY_NUMBER = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d{1,3})?")
MISSING = frozenset(("nan", "null", "none", "na", "n/a", "#n/a", "nat", "-", "--", "?"))
DECIMALS = 15  # the engine's longest fraction
SMALLEST_SCALE = Decimal("1e-6")  # below this largest value, 15 decimals would lose digits that matter
TIME_NAMES = frozenset(("ts", "time", "timestamp", "datetime", "date", "epoch", "unix", "zaman", "tarih", "saat"))
EPOCHS = ((10 ** 9, 4 * 10 ** 9, 1), (10 ** 12, 4 * 10 ** 12, 1000))  # 2001 to 2096 in seconds or milliseconds
CLOCK = r"(\d{1,2}):(\d{2})(?::(\d{2})(?:\.(\d{1,6}))?)?(?: ?([AaPp])[Mm])?"
DAY_MONTH = re.compile(r"(\d{1,2})([./-])(\d{1,2})\2(\d{4})(?:[T ]+%s)?" % CLOCK)
YEAR_FIRST = re.compile(r"(\d{4})([./])(\d{1,2})\2(\d{1,2})(?:[T ]+%s)?" % CLOCK)
ISO_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
TIME_ONLY = re.compile(r"(\d{1,2})([:.])(\d{2})(?:\2(\d{2}))?")
STARTS_AS_NUMBER = re.compile(r"[+-]?\d+(?:[.,]\d+)?\s*[^\d\s:/.,-]{1,8}")
CELL_REF = re.compile(r"([A-Z]{1,3})(\d+)")


def normalize(payload):
    """Return ``{"csv": bytes, "format", "delimiter", "encoding", "sheet", "decimal_comma", "read_as", "unread", "rows",
    "columns"}``."""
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
    missing = _missing_words(rows)
    converted = _decimal_commas(rows)
    read_as = {"missing": missing, "numbers": _long_numbers(rows), "dates": _dates(rows), "joined": _join_clock(rows)}
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows(rows)
    body = out.getvalue().encode("utf-8")
    if len(body) > MAX_BYTES:
        raise InputRejected("The converted table exceeds the %d-byte limit" % MAX_BYTES)
    return {"csv": body, **meta, "decimal_comma": converted, "read_as": read_as, "unread": _unread(rows),
            "rows": len(rows) - 1, "columns": len(rows[0])}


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


def _columns(rows):
    """(index, trimmed name, trimmed filled cells) of every column that has a filled cell."""
    for index, name in enumerate(rows[0]):
        filled = [cell for cell in (row[index].strip() for row in rows[1:]) if cell]
        if filled:
            yield index, name.strip(), filled


def _mostly(filled, test):
    """At least the engine's ROLE_SHARE of the cells pass; the others stay as they are and the engine reports them."""
    return sum(1 for cell in filled if test(cell)) >= ROLE_SHARE * len(filled)


def _missing_words(rows):
    """Empty the cells that say "no value" in a column whose other cells are numbers; return {name: how many}."""
    found = {}
    for index, name, filled in _columns(rows):
        values = [cell for cell in filled if cell.casefold() not in MISSING]
        if not values and not any(cell.casefold().strip("#")[0] == "n" for cell in filled):
            continue  # a column of nothing but dashes or question marks says nothing about numbers
        if len(values) == len(filled) or not _mostly(values, lambda v: ANY_NUMBER.fullmatch(v) or COMMA_NUMBER.fullmatch(v)):
            continue
        for row in rows[1:]:
            if row[index].strip().casefold() in MISSING:
                row[index] = ""
        found[name] = len(filled) - len(values)
    return found


def _decimal_commas(rows):
    """Turn ``12,5`` and ``1.234,5`` into ``12.5`` and ``1234.5`` in columns of such numbers; return their names."""
    converted = []
    for index, name, filled in _columns(rows):
        if not any("," in v for v in filled) or not _mostly(filled, COMMA_NUMBER.fullmatch):
            continue
        for row in rows[1:]:
            value = row[index].strip()
            row[index] = value.replace(".", "").replace(",", ".") if COMMA_NUMBER.fullmatch(value) else row[index]
        converted.append(name)
    return converted


def _plain(text):
    """The number as plain decimal text with at most DECIMALS decimals."""
    out = format(round(Decimal(text), DECIMALS), "f")
    out = out.rstrip("0").rstrip(".") if "." in out else out
    return "0" if out == "-0" else out


def _long_numbers(rows):
    """Write ``1.2e-05`` and over-long fractions as decimals the engine reads; return the names of the columns.

    A column whose values are all so small that 15 decimals would lose digits that matter, or so large that the engine
    cannot read them, is left alone and ends up in ``unread``."""
    converted = []
    for index, name, filled in _columns(rows):
        odd = {v for v in filled if ANY_NUMBER.fullmatch(v) and kind_of(v) not in ("integer", "decimal")}
        if not odd or not _mostly(filled, ANY_NUMBER.fullmatch):
            continue
        try:
            plain = {v: _plain(v) for v in odd}
        except InvalidOperation:  # more digits than the decimal context holds
            continue
        largest = max(abs(Decimal(v)) for v in filled if ANY_NUMBER.fullmatch(v))
        if 0 < largest < SMALLEST_SCALE or any(kind_of(v) not in ("integer", "decimal") for v in plain.values()):
            continue
        for row in rows[1:]:
            row[index] = plain.get(row[index].strip(), row[index])
        converted.append(name)
    return converted


def _moment(year, month, day, clock):
    """ISO 8601 text of the parts, or None when they are no date. ``clock`` is CLOCK's five groups."""
    hour, minute, second, fraction, half = clock
    try:
        if hour is None:
            return datetime(int(year), int(month), int(day)).date().isoformat()
        hours = int(hour)
        if half is not None:
            if not 1 <= hours <= 12:
                return None
            hours = hours % 12 + (12 if half in "Pp" else 0)
        return datetime(int(year), int(month), int(day), hours, int(minute), int(second or 0),
                        int((fraction or "0").ljust(6, "0"))).isoformat()
    except ValueError:
        return None


def _travel(moments):
    """Seconds walked from record to record: small when day and month are read the right way round."""
    stamps = [datetime.fromisoformat(m) for m in moments]
    return sum(abs((b - a).total_seconds()) for a, b in zip(stamps, stamps[1:]))


def _written_dates(filled):
    """({cell: ISO text}, how it was read) for a column of written dates, else None."""
    cells = set(filled)
    readings = []
    for order in ("day_first", "month_first"):
        out = {}
        for cell in cells:
            m = DAY_MONTH.fullmatch(cell)
            if m:
                first, second = m.group(1), m.group(3)
                day, month = (first, second) if order == "day_first" else (second, first)
                out[cell] = _moment(m.group(4), month, day, m.groups()[4:])
        readings.append((order, {c: v for c, v in out.items() if v is not None}))
    year = {}
    for cell in cells:
        m = YEAR_FIRST.fullmatch(cell)
        moment = m and _moment(m.group(1), m.group(3), m.group(4), m.groups()[4:])
        if moment:
            year[cell] = moment
    readings.append(("year_first", year))
    usable = [(order, out) for order, out in readings if _mostly(filled, out.__contains__)]
    if not usable:
        return None
    order, out = min(usable, key=lambda r: (-sum(c in r[1] for c in filled), _travel([r[1][c] for c in filled if c in r[1]])))
    return out, order


def _unix(name, filled):
    """({cell: ISO text in UTC}, "unix") for whole Unix seconds or milliseconds under a time name, else None."""
    if not TIME_NAMES & set(re.split(r"[^a-z]+", name.casefold())):
        return None
    if not all(re.fullmatch(r"\d{10}|\d{13}", v) for v in filled):
        return None
    numbers = [int(v) for v in filled]
    for low, high, per_second in EPOCHS:
        if all(low <= n < high for n in numbers):
            return {v: (datetime(1970, 1, 1) + timedelta(milliseconds=int(v) * 1000 // per_second)).isoformat()
                    for v in set(filled)}, "unix"
    return None


def _dates(rows):
    """Write other date styles as ISO 8601; return {name: "day_first", "month_first", "year_first" or "unix"}."""
    found = {}
    for index, name, filled in _columns(rows):
        read = _written_dates(filled) or _unix(name, filled)
        if read is None:
            continue
        for row in rows[1:]:
            row[index] = read[0].get(row[index].strip(), row[index])
        found[name] = read[1]
    return found


def _join_clock(rows):
    """Join a date column and the time column right after it into one time stamp; return [[date name, time name]]."""
    columns = {index: (name, filled) for index, name, filled in _columns(rows)}
    joined = []
    for index in sorted(columns, reverse=True):
        after = columns.get(index + 1)
        if after is None or not _mostly(columns[index][1], ISO_DAY.fullmatch) or not _mostly(after[1], _is_time):
            continue
        for row in rows[1:]:
            day, clock = row[index].strip(), row[index + 1].strip()
            m = TIME_ONLY.fullmatch(clock)
            if ISO_DAY.fullmatch(day) and m and _is_time(clock):
                row[index] = "%sT%02d:%s:%s" % (day, int(m.group(1)), m.group(3), m.group(4) or "00")
            else:  # half a time stamp is none; the engine reports the odd cell
                row[index] = (day + " " + clock).strip()
        for row in rows:
            del row[index + 1]
        joined.append([columns[index][0], after[0]])
    return joined[::-1]


def _is_time(text):
    """``14:05``, ``14:05:30`` or ``14.05.30``; ``14.05`` alone is a number."""
    m = TIME_ONLY.fullmatch(text)
    return bool(m and (m.group(2) == ":" or m.group(4)) and int(m.group(1)) < 24 and int(m.group(3)) < 60
                and int(m.group(4) or 0) < 60)


def _unread(rows):
    """Names of the text columns whose cells are a number with something after it, such as ``23.4 C``."""
    return [name for _, name, filled in _columns(rows)
            if _mostly(filled, lambda v: STARTS_AS_NUMBER.fullmatch(v) or ANY_NUMBER.fullmatch(v))
            and not _mostly(filled, lambda v: kind_of(v) in ("integer", "decimal"))]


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
