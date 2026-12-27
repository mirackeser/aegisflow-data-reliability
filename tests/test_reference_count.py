# SPDX-License-Identifier: Apache-2.0
"""The measurement of how many reference files are enough (aegisflow_dr.reference_count_eval)."""
from concurrent.futures import ThreadPoolExecutor
import contextlib
import io
import json
from pathlib import Path
import unittest
from unittest import mock

from aegisflow_dr import reference_count_eval as E


class ReferenceCountTests(unittest.TestCase):
    def test_every_count_judges_the_same_files(self):
        with mock.patch.object(E, "VARIANTS", ("clean", "unit")):
            cases = E.one(9000)
        self.assertEqual([(c["count"], c["variant"]) for c in cases], [(n, v) for n in E.COUNTS for v in ("clean", "unit")])
        self.assertEqual(len({tuple(c["sensors"]) for c in cases if c["variant"] == "unit"}), 1)
        for case in cases:
            self.assertLessEqual(set(case["named"]["variation"]), set(case["named"]["full"]))
            self.assertEqual(case["found"]["full"], case["variant"] == "unit")
        for case in (c for c in cases if c["count"] == 1):
            self.assertEqual(case["named"]["variation"], case["named"]["full"], "one reference has no variation of its own")

    def test_the_command_line(self):
        with mock.patch.object(E, "VARIANTS", ("clean", "process", "unit")), mock.patch.object(E, "ProcessPoolExecutor", ThreadPoolExecutor):
            for extra in ([], ["--json", "--jobs", "2"]):
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    E.main(["--groups", "1", *extra])
                if extra:
                    self.assertEqual(json.loads(out.getvalue())["5"]["full"]["found"], [1, 1])
                else:
                    self.assertIn("| 5 | variation | ", out.getvalue())

    def test_the_report_and_the_page_quote_the_measurement(self):
        root = Path(__file__).parents[1]
        report = (root / "docs/evaluation/reference-count.md").read_text(encoding="utf-8")
        for row in ("| 1 | full | 64/100", "| 5 | full | 22/100"):
            self.assertIn(row, report)
        line = next(x for x in (root / "apps/local/strings.js").read_text(encoding="utf-8").splitlines() if x.startswith("'sa.fewrefs'"))
        for text in ("64 of 100", "with five 22", "100 dosyanın 64", "beşle 22"):
            self.assertIn(text, line)


if __name__ == "__main__":
    unittest.main()
