# SPDX-License-Identifier: Apache-2.0
"""The relation benchmark (``aegisflow_dr.relations_eval``): generated files, detectors and the summary."""
import contextlib
import io
import json
import unittest

from aegisflow_dr import relations_eval as E


class RelationsEvalTests(unittest.TestCase):
    def test_series(self):
        rows, start = E.series(0, "clean")
        self.assertEqual((len(rows), start), (E.RECORDS, None))
        self.assertEqual(E.series(0, "clean"), (rows, start), "the files are reproducible")
        self.assertEqual(E.series(0, "decouple_all")[1], 0)
        self.assertTrue(100 <= E.series(0, "decouple_late")[1] <= 299)
        lagged, start = E.series(0, "lag_8")
        self.assertEqual(start, 0)
        temp, pressure = [float(r[1]) for r in lagged], [float(r[2]) for r in lagged]
        # Pressure follows temp 8 records late: its value at i matches temp at i - 8 better than at i.
        def err(shift):
            return sum(abs(100 + 0.8 * (temp[i - shift] - 20) - pressure[i]) for i in range(20, 400))
        self.assertLess(err(8), err(0))
        self.assertTrue(E.csv_bytes(rows).startswith(b"ts,temp_c,pressure_kpa,flow_lpm\n"))

    def test_run_and_summary(self):
        cases = E.run(groups=2)
        self.assertEqual(len(cases), 2 * len(E.VARIANTS))
        summary = E.summarise(cases)
        self.assertEqual((summary["groups"], summary["records"], summary["version"]), (2, E.RECORDS, E.VERSION))
        self.assertEqual(summary["false_alarms"]["windows"]["hits"], 0)
        self.assertEqual(summary["by_variant"]["decouple_all"]["windows"]["hits"], 2)
        self.assertEqual(summary["unrelated_pair_findings"], 0)
        self.assertEqual(summary["any_detector"]["n"], 2 * len(E.FAULTY))
        self.assertIn("| decouple_late |", E.markdown(summary))
        empty = E.summarise([])
        self.assertEqual(empty["start_error"], {"cases": 0, "median": None, "p95": None, "earliest": None, "latest": None})
        self.assertIsNone(empty["false_alarms"]["windows"]["rate"])

    def test_main(self):
        for argv in (["--groups", "1", "--json"], ["--groups", "1", "--seed", "5"]):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                summary = E.main(argv)
            self.assertEqual(summary["groups"], 1)
        self.assertIn("|", out.getvalue())
        with contextlib.redirect_stdout(io.StringIO()) as first:
            E.main(["--groups", "1", "--json"])
        self.assertEqual(json.loads(first.getvalue())["seed"], E.SEED)


if __name__ == "__main__":
    unittest.main()
