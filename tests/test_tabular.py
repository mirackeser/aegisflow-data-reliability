# SPDX-License-Identifier: Apache-2.0
import io
import struct
import unittest
import zipfile

from aegisflow_dr import tabular as tb
from aegisflow_dr.pipeline import InputRejected
from aegisflow_dr.profiling import profile_csv

NS = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" ' \
     'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
RELS = '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">%s</Relationships>'


def workbook(sheet_xml, *, shared=None, styles=None, book=None, rels=None, extra=None, target="worksheets/sheet1.xml"):
    """A minimal .xlsx: workbook, its relationships, one worksheet and optional shared strings and styles."""
    parts = {
        "xl/workbook.xml": book or '<workbook %s><sheets><sheet name="Ölçümler" sheetId="1" r:id="rId1"/></sheets></workbook>' % NS,
        "xl/_rels/workbook.xml.rels": rels or RELS % ('<Relationship Id="rId1" Target="%s"/>' % target),
        "xl/worksheets/sheet1.xml": '<worksheet %s><sheetData>%s</sheetData></worksheet>' % (NS, sheet_xml),
    }
    if shared is not None:
        parts["xl/sharedStrings.xml"] = '<sst %s>%s</sst>' % (NS, shared)
    if styles is not None:
        parts["xl/styles.xml"] = '<styleSheet %s>%s</styleSheet>' % (NS, styles)
    parts.update(extra or {})
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, text in parts.items():
            archive.writestr(name, text)
    return buffer.getvalue()


def row(number, *cells):
    return '<row r="%d">%s</row>' % (number, "".join(cells))


SHEET = "xl/worksheets/sheet1.xml"


def damaged(method, *, data=None, flags=0, method_id=None, last_name_byte=None, directory_offset=None):
    """A valid workbook stored with ``method``, then damaged in one way: ``data(bytes, start)`` edits the worksheet's
    stored bytes; ``flags``, ``method_id`` and ``last_name_byte`` edit its central-directory entry; ``directory_offset``
    edits where the end record says the directory starts."""
    original = zipfile.ZipFile(io.BytesIO(workbook(row(1, '<c r="A1"><v>1</v></c>') * 40)))
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", method) as archive:
        for item in original.infolist():
            archive.writestr(item.filename, original.read(item))
    payload = bytearray(buffer.getvalue())
    info = zipfile.ZipFile(io.BytesIO(bytes(payload))).getinfo(SHEET)
    if data is not None:
        name_length, extra_length = struct.unpack("<HH", payload[info.header_offset + 26:info.header_offset + 30])
        data(payload, info.header_offset + 30 + name_length + extra_length)
    entry = payload.find(b"PK\x01\x02")
    while bytes(payload[entry + 46:entry + 46 + len(SHEET)]) != SHEET.encode():
        entry = payload.find(b"PK\x01\x02", entry + 4)
    if flags:
        payload[entry + 8:entry + 10] = struct.pack("<H", struct.unpack("<H", payload[entry + 8:entry + 10])[0] | flags)
    if method_id is not None:
        payload[entry + 10:entry + 12] = struct.pack("<H", method_id)
    if last_name_byte is not None:
        payload[entry + 46 + len(SHEET) - 1] = last_name_byte
    if directory_offset is not None:
        end = payload.rfind(b"PK\x05\x06")
        payload[end + 16:end + 20] = struct.pack("<I", directory_offset)
    return bytes(payload)


def lines(result):
    return result["csv"].decode().splitlines()


class TextTableTests(unittest.TestCase):
    def test_comma_csv_passes_through_unchanged(self):
        source = b"ts,temp_c\n2026-01-01T00:00:00,21.5\n2026-01-01T00:01:00,21.7\n"
        result = tb.normalize(source)
        self.assertEqual(result["csv"], source)
        self.assertEqual((result["format"], result["delimiter"], result["encoding"], result["sheet"]), ("text", ",", "utf-8", None))
        self.assertEqual((result["rows"], result["columns"], result["decimal_comma"]), (2, 2, []))

    def test_turkish_semicolon_csv_with_decimal_commas_and_thousands(self):
        source = "zaman;sıcaklık;basınç;not\r\n2026-01-01T00:00:00;21,5;1.013,25;açık\r\n" \
                 "2026-01-01T00:01:00;-0,75;998;kapalı\r\n2026-01-01T00:02:00;;1.001,5;x\r\n".encode("cp1254")
        result = tb.normalize(source)
        self.assertEqual((result["delimiter"], result["encoding"]), (";", "cp1254"))
        self.assertEqual(result["decimal_comma"], ["sıcaklık", "basınç"])
        self.assertEqual(lines(result), ["zaman,sıcaklık,basınç,not", "2026-01-01T00:00:00,21.5,1013.25,açık",
                                         "2026-01-01T00:01:00,-0.75,998,kapalı", "2026-01-01T00:02:00,,1001.5,x"])
        self.assertEqual(profile_csv(result["csv"])["records"], 3)

    def test_tab_separated_with_bom(self):
        result = tb.normalize("﻿a\tb\n1\t2,5\n".encode())
        self.assertEqual((result["delimiter"], lines(result)), ("\t", ["a,b", "1,2.5"]))

    def test_mixed_column_is_left_alone(self):
        result = tb.normalize(b"a;b\n1,5;x\nabc;y\n")
        self.assertEqual((result["decimal_comma"], lines(result)), ([], ["a,b", '"1,5",x', "abc,y"]))

    def test_column_without_commas_is_left_alone(self):
        self.assertEqual(lines(tb.normalize(b"a;b\n1.234;2\n5;6\n")), ["a,b", "1.234,2", "5,6"])

    def test_single_column_falls_back_to_comma(self):
        result = tb.normalize(b"value\n1\n2\n")
        self.assertEqual((result["delimiter"], result["columns"]), (",", 1))

    def test_uneven_semicolons_do_not_win(self):
        self.assertEqual(tb.normalize(b"a,b\n1;2,3\n4,5\n")["delimiter"], ",")

    def test_blank_rows_and_trailing_empty_columns_are_trimmed(self):
        result = tb.normalize(b"a;b;;\n1;2;;\n;;;\n\n3;4;;\n")
        self.assertEqual(lines(result), ["a,b", "1,2", "3,4"])

    def read(self, text):
        result = tb.normalize(text.encode())
        return lines(result)[1:], result["read_as"], result["unread"]

    def test_numbers_as_python_writes_them(self):
        rows, how, unread = self.read("a,b,c\n1.2e-05,0.12345678901234568,.5\n-3E2,1.5,7.\n0.0,-1e-17,2\n")
        self.assertEqual(rows, ["0.000012,0.123456789012346,0.5", "-300,1.5,7", "0.0,0,2"])
        self.assertEqual((how["numbers"], unread), (["a", "b", "c"], []))
        self.assertEqual([c["role"] for c in profile_csv(tb.normalize(b"a\n1e-3\n2e-3\n")["csv"])["columns"]], ["numeric"])

    def test_numbers_that_would_lose_digits_are_left_and_named(self):
        rows, how, unread = self.read("tiny,huge,wide\n1.5e-9,1e20,%s.1\n2.5e-9,2e20,2\n" % ("9" * 40))
        self.assertEqual((rows[1], how["numbers"], unread), ("2.5e-9,2e20,2", [], ["tiny", "huge", "wide"]))

    def test_one_bad_cell_does_not_turn_the_column_into_text(self):
        cells = ["1,5"] * 19 + ["hata"]
        rows, _, _ = self.read("a;b\n" + "".join("%s;%de-1\n" % (c, i) for i, c in enumerate(cells, 1)))
        self.assertEqual((rows[0], rows[-1]), ("1.5,0.1", "hata,2"))

    def test_missing_words_in_number_columns(self):
        rows, how, unread = self.read("a;b;c;d;e\n1,5;x;NaN;-;1\nnull;-;nan;?;2\nN/A;y;NaN;-;3\n")
        self.assertEqual(rows, ["1.5,x,,-,1", ",-,,?,2", ",y,,-,3"])
        self.assertEqual((how["missing"], unread), ({"a": 2, "c": 3}, []))

    def test_written_dates(self):
        cases = {("27.12.2026 14:05", "28.12.2026 14:05:30.25"): ("2026-12-27T14:05:00", "2026-12-28T14:05:30.250000", "day_first"),
                 ("12/27/2026 2:05 PM", "12/28/2026 12:00 AM"): ("2026-12-27T14:05:00", "2026-12-28T00:00:00", "month_first"),
                 ("2026/12/27 14:05", "2026/12/28 14:05"): ("2026-12-27T14:05:00", "2026-12-28T14:05:00", "year_first"),
                 ("03/04/2026", "03/04/2026"): ("2026-04-03", "2026-04-03", "day_first"),  # nothing tells: day first
                 # both orders are dates; one day apart is taken, not one month
                 ("03/04/2026", "03/05/2026"): ("2026-03-04", "2026-03-05", "month_first"),
                 ("03/04/2026", "04/04/2026"): ("2026-04-03", "2026-04-04", "day_first")}
        for (first, second), (a, b, order) in cases.items():
            rows, how, _ = self.read("ts;v\n%s;1\n%s;2\n" % (first, second))
            self.assertEqual((rows, how["dates"]), ([a + ",1", b + ",2"], {"ts": order}), first)

    def test_what_is_no_date_stays(self):
        for text in ("31.02.2026", "13:05", "27.12.2026 25:00", "12/27/2026 13:05 PM", "v1.2.2026", "2026/13/01"):
            rows, how, _ = self.read("ts;v\n%s;1\n" % text)
            self.assertEqual((rows, how["dates"]), ([text + ",1"], {}), text)
        rows, how, _ = self.read("ts;v\n" + "27.12.2026 14:05;1\n" * 19 + "bozuk;1\n")
        self.assertEqual((rows[0], rows[-1], how["dates"]), ("2026-12-27T14:05:00,1", "bozuk,1", {"ts": "day_first"}))

    def test_unix_time(self):
        rows, how, _ = self.read("time,id,zaman_ms\n1767225600,1767225600,1767225600500\n1767225660,1767225661,1767225660500\n")
        self.assertEqual(rows[1], "2026-01-01T00:01:00,1767225661,2026-01-01T00:01:00.500000")
        self.assertEqual(how["dates"], {"time": "unix", "zaman_ms": "unix"})
        for text in ("12345", "5000000000", "1767225600.5"):  # not ten digits, after 2096, not whole
            self.assertEqual(self.read("time,v\n%s,1\n" % text)[1]["dates"], {}, text)

    def test_date_and_time_columns_are_joined(self):
        rows, how, _ = self.read("Date;Time;CO\n10/03/2004;18.00.00;2,6\n13/03/2004;19.00.00;2\n")
        self.assertEqual((rows, how["joined"]), (["2004-03-10T18:00:00,2.6", "2004-03-13T19:00:00,2"], [["Date", "Time"]]))
        rows, how, _ = self.read("d,t,v\n" + "2026-01-01,9:05,1\n" * 19 + "2026-01-01,,1\n")
        self.assertEqual((rows[0], rows[-1]), ("2026-01-01T09:05:00,1", "2026-01-01,1"))
        for text in ("2026-01-01,18.05,1", "2026-01-01,25:00,1", "2026-01-01T10:00:00,9:05,1"):  # a number, no time, complete
            self.assertEqual(self.read("d,t,v\n%s\n" % text)[1]["joined"], [], text)

    def test_numbers_with_a_unit_are_named(self):
        self.assertEqual(self.read("ts,a,b,c\n13:05,23.4 C,5%,A1\n13:06,23.5 C,6%,A2\n")[2], ["a", "b"])

    def test_text_refusals(self):
        cases = {b"": "empty", b"x" * (tb.MAX_INPUT_BYTES + 1): "limit", b"\xd0\xcf\x11\xe0rest": ".xls",
                 b"a,b\n\x81\x8d,1\n": "encoding", b"a,b\n1,\x00\n": "NUL", b'a,b\n"1"x,2\n': "could not be read",
                 b"a,b\n": "header row", b"a\n" + b"1\n" * (tb.MAX_ROWS + 1): "data records",
                 (",".join("c%d" % i for i in range(tb.MAX_COLUMNS + 1)) + "\n" + ",".join("1" * (tb.MAX_COLUMNS + 1)) + "\n").encode(): "columns",
                 # under the upload limit, but quoting every "a,b" cell makes the converted CSV larger than MAX_BYTES
                 (";".join("c%d" % i for i in range(20)) + "\n" + (";".join(["a,b"] * 20) + "\n") * 50_000).encode():
                     "converted table"}
        for payload, message in cases.items():
            with self.assertRaises(InputRejected, msg=message) as caught:
                tb.normalize(payload)
            self.assertIn(message, str(caught.exception))
        with self.assertRaises(InputRejected):
            tb.normalize("text")


class WorkbookTests(unittest.TestCase):
    STYLES = ('<numFmts count="2"><numFmt numFmtId="164" formatCode="yyyy\\-mm\\-dd hh:mm:ss"/>'
              '<numFmt numFmtId="165" formatCode="0.00&quot; kPa&quot;"/></numFmts>'
              '<cellXfs><xf numFmtId="0"/><xf numFmtId="164"/><xf numFmtId="14"/><xf numFmtId="20"/><xf numFmtId="165"/>'
              '<xf/></cellXfs>')

    def test_first_sheet_with_shared_strings_dates_and_numbers(self):
        sheet = (row(1, '<c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c><c r="C1" t="inlineStr"><is><t>basınç</t></is></c>'
                     '<c r="D1" t="s"><v>2</v></c><c r="E1" t="str"><v>etiket</v></c>')
                 + row(2, '<c r="A2" s="1"><v>46023</v></c><c r="B2"><v>21.5</v></c><c r="C2" s="4"><v>1.5E-3</v></c>'
                       '<c r="D2" t="b"><v>1</v></c><c r="E2" t="e"><v>#DIV/0!</v></c>')
                 + row(3, '<c r="A3" s="1"><v>46023.000694444445</v></c><c r="B3"><v>2.0E1</v></c><c r="C3"><v>1E+20</v></c>'
                       '<c r="D3" t="b"><v>0</v></c><c r="E3" t="d"><v>2026-01-01</v></c>')
                 + row(4, '<c r="A4" s="2"><v>46024</v></c><c r="B4" s="3"><v>0.5</v></c><c r="C4" s="5"><v>7</v></c><c r="D4"/>'))
        shared = '<si><t>zaman</t></si><si><r><t>sıcak</t></r><r><t>lık</t></r><rPh><t>x</t></rPh></si><si><t/></si>'
        result = tb.normalize(workbook(sheet, shared=shared, styles=self.STYLES))
        self.assertEqual((result["format"], result["sheet"], result["delimiter"]), ("xlsx", "Ölçümler", None))
        self.assertEqual(lines(result), [
            "zaman,sıcaklık,basınç,,etiket",
            "2026-01-01T00:00:00,21.5,0.0015,true,",
            "2026-01-01T00:01:00,20,100000000000000000000,false,2026-01-01",
            "2026-01-02,12:00:00,7,,"])

    def test_milliseconds_time_only_and_1904_dates(self):
        book = '<workbook %s><workbookPr date1904="1"/><sheets><sheet name="S" sheetId="1" r:id="rId1"/></sheets></workbook>' % NS
        styles = '<cellXfs><xf numFmtId="0"/><xf numFmtId="22"/><xf numFmtId="164"/></cellXfs><numFmts><numFmt numFmtId="164" formatCode="[h]:mm:ss"/></numFmts>'
        sheet = row(1, '<c r="A1" t="inlineStr"><is><t>t</t></is></c><c r="B1" t="inlineStr"><is><t>d</t></is></c>') + \
            row(2, '<c r="A2" s="1"><v>0.5000057870370</v></c><c r="B2" s="2"><v>0.25</v></c>')
        self.assertEqual(lines(tb.normalize(workbook(sheet, styles=styles, book=book)))[1], "1904-01-01T12:00:00.500,06:00:00")

    def test_rows_without_references_and_absolute_targets(self):
        sheet = '<row><c t="inlineStr"><is><t>a</t></is></c><c t="inlineStr"><is><t>b</t></is></c></row>' \
                '<row><c><v>1</v></c><c><v>2</v></c></row><row r="9"/>'
        result = tb.normalize(workbook(sheet, target="/xl/worksheets/sheet1.xml"))
        self.assertEqual(lines(result), ["a,b", "1,2"])

    def test_styles_without_cell_formats_empty_strings_and_empty_sheets(self):
        sheet = row(1, '<c r="A1" t="inlineStr"><is><t>a</t></is></c><c r="B1" t="inlineStr"/>') + \
            row(2, '<c r="A2" s="0"><v>3</v></c><c r="B2" t="inlineStr"><is/></c>')
        self.assertEqual(lines(tb.normalize(workbook(sheet, styles="<fonts/>"))), ["a", "3"])
        for empty in (workbook(""), workbook("", extra={"xl/worksheets/sheet1.xml": '<worksheet %s/>' % NS})):
            with self.assertRaises(InputRejected) as caught:
                tb.normalize(empty)
            self.assertIn("header row", str(caught.exception))

    def test_format_kinds(self):
        self.assertEqual(tb._format_kind("dd.mm.yyyy hh:mm"), "datetime")
        self.assertEqual(tb._format_kind("dd.mm.yyyy"), "date")
        self.assertEqual(tb._format_kind("hh:mm"), "time")
        self.assertIsNone(tb._format_kind('0.0"d"\\h[Red]'))

    def test_workbook_refusals(self):
        bad_cell = lambda cell: workbook(row(1, '<c r="A1" t="inlineStr"><is><t>a</t></is></c>') + row(2, cell),
                                         styles='<cellXfs><xf numFmtId="0"/><xf numFmtId="14"/></cellXfs>')
        no_sheet = '<workbook %s><sheets/></workbook>' % NS
        cases = {
            b"PK\x03\x04broken": "not a valid .xlsx",
            workbook("", book=no_sheet): "no worksheet",
            workbook("", rels=RELS % '<Relationship Id="rId9" Target="x.xml"/>'): "could not be found",
            workbook("", target=""): "could not be found",
            workbook("", target="worksheets/missing.xml"): "missing xl/worksheets/missing.xml",
            workbook("", extra={"xl/sharedStrings.xml": "<!DOCTYPE x><sst/>"}): "document type",
            workbook("", extra={"xl/sharedStrings.xml": "<sst"}): "not valid XML",
            bad_cell('<c r="A2" t="s"><v>4</v></c>'): "shared string",
            bad_cell('<c r="A2"><v>abc</v></c>'): "unreadable number",
            bad_cell('<c r="A2" s="1"><v>abc</v></c>'): "unreadable value",
            bad_cell('<c r="A2" s="1"><v>1e300</v></c>'): "out of range",
            workbook(row(tb.MAX_ROWS + 3, '<c r="A1"><v>1</v></c>')): "data records",
            workbook("".join(row(n, '<c><v>1</v></c>') for n in range(1, tb.MAX_ROWS + 4))): "data records",
            workbook(row(1, '<c r="FZ1"><v>1</v></c>')): "columns",
        }
        for payload, message in cases.items():
            with self.assertRaises(InputRejected, msg=message) as caught:
                tb.normalize(payload)
            self.assertIn(message, str(caught.exception))

    def test_damaged_or_unusual_archives_are_refused_as_invalid_workbooks(self):
        # Each case once escaped the reader as a raw error (named after it) and the page got no answer at all.
        cases = {
            "BadZipFile (bad CRC)": damaged(zipfile.ZIP_STORED, data=lambda d, s: d.__setitem__(s + 10, d[s + 10] ^ 1)),
            "zlib.error": damaged(zipfile.ZIP_DEFLATED, data=lambda d, s: d.__setitem__(slice(s + 3, s + 13), b"\xff" * 10)),
            "OSError (bzip2)": damaged(zipfile.ZIP_BZIP2, data=lambda d, s: d.__setitem__(slice(s + 4, s + 14), bytes(10))),
            "LZMAError": damaged(zipfile.ZIP_LZMA, data=lambda d, s: d.__setitem__(slice(s + 9, s + 19), b"\xff" * 10)),
            "RuntimeError (encrypted)": damaged(zipfile.ZIP_DEFLATED, flags=0x1),
            "NotImplementedError (method)": damaged(zipfile.ZIP_DEFLATED, method_id=99),
            "UnicodeDecodeError (name)": damaged(zipfile.ZIP_DEFLATED, flags=0x800, last_name_byte=0xFF),
            "ValueError (negative seek)": damaged(zipfile.ZIP_DEFLATED, directory_offset=10 ** 6),
        }
        for label, payload in cases.items():
            with self.assertRaises(InputRejected, msg=label) as caught:
                tb.normalize(payload)
            self.assertEqual(str(caught.exception), "The file is not a valid .xlsx workbook", label)

    def test_parts_share_one_size_budget(self):
        original = tb.MAX_XML_BYTES
        tb.MAX_XML_BYTES = 300
        try:
            with self.assertRaises(InputRejected) as caught:
                tb.normalize(workbook(row(1, '<c r="A1"><v>1</v></c>') * 10))
        finally:
            tb.MAX_XML_BYTES = original
        self.assertIn("too large", str(caught.exception))
