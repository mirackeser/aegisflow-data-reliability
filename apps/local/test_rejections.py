# SPDX-License-Identifier: Apache-2.0
"""The upload limits the analysis page shows are the engine's, and every size, row, column, empty-file or invalid-workbook
rejection the engine raises has a translation on the page (strings.js ``REJECTIONS``). The messages are produced by the engine here,
not copied, so a reworded message fails this test instead of reaching a Turkish page in English."""
from pathlib import Path
import re
import unittest

from aegisflow_dr import profiling, tabular
from aegisflow_dr.pipeline import InputRejected

HERE = Path(__file__).resolve().parent


def _js_patterns():
    source = (HERE / "strings.js").read_text(encoding="utf-8")
    block = source[source.index("const REJECTIONS=["):source.index("function rejectReason")]
    return [re.compile(p) for p in re.findall(r"\[/(\^.*?\$)/,'rej\.", block)]


def _message(call, payload):
    try:
        call(payload)
    except InputRejected as error:
        return str(error)
    raise AssertionError("not rejected")


class UploadLimitTests(unittest.TestCase):
    def test_the_limits_under_the_upload_area_are_the_engines(self):
        source = (HERE / "sensor.js").read_text(encoding="utf-8")
        limits = re.search(r"const SA_LIMITS=\{rows:(\d+),columns:(\d+),csvBytes:(\d+),fileBytes:SA_MAX_BYTES\}", source)
        max_bytes = re.search(r"SA_MAX_BYTES=([\d_]+)", source)
        self.assertIsNotNone(limits)
        self.assertEqual([int(v) for v in limits.groups()], [profiling.MAX_ROWS, profiling.MAX_COLUMNS, profiling.MAX_BYTES])
        self.assertEqual(int(max_bytes.group(1).replace("_", "")), tabular.MAX_INPUT_BYTES)
        self.assertEqual((tabular.MAX_ROWS, tabular.MAX_COLUMNS, tabular.MAX_BYTES),
                         (profiling.MAX_ROWS, profiling.MAX_COLUMNS, profiling.MAX_BYTES))

    def test_every_size_row_column_and_empty_rejection_is_translated(self):
        patterns = _js_patterns()
        self.assertEqual(len(patterns), 9)
        rows = b"v\n" + b"1\n" * (profiling.MAX_ROWS + 1)
        wide = (",".join("c%d" % i for i in range(profiling.MAX_COLUMNS + 1)) + "\n" + ",".join(["1"] * 41) + "\n").encode()
        # Under the upload limit, but quoting every "a,b" cell makes the converted CSV larger than the CSV limit.
        grows = (";".join("c%d" % i for i in range(20)) + "\n" + (";".join(["a,b"] * 20) + "\n") * 50_000).encode()
        self.assertLess(len(grows), tabular.MAX_INPUT_BYTES)
        messages = [
            _message(tabular.normalize, b""),
            _message(tabular.normalize, b"x" * (tabular.MAX_INPUT_BYTES + 1)),
            _message(tabular.normalize, b"v\n"),
            _message(tabular.normalize, rows),
            _message(tabular.normalize, wide),
            _message(tabular.normalize, grows),
            _message(profiling.read_table, b"x" * (profiling.MAX_BYTES + 1)),
            _message(profiling.read_table, rows),
            _message(profiling.read_table, b""),
            _message(profiling.read_table, wide),
            _message(profiling.read_table, b"v\n"),
            _message(tabular.normalize, b"PK\x03\x04broken"),
        ]
        self.assertEqual(messages[0], "The file is empty")
        self.assertEqual(messages[3], "The table exceeds 100000 data records")
        self.assertEqual(messages[5], "The converted table exceeds the 5000000-byte limit")
        self.assertEqual(messages[11], "The file is not a valid .xlsx workbook")
        for message in messages:
            self.assertTrue(any(p.match(message) for p in patterns), message)


if __name__ == "__main__":
    unittest.main()
