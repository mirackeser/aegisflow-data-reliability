# SPDX-License-Identifier: Apache-2.0
import contextlib
import io
import json
import unittest

from aegisflow_dr import rules_eval as E


class RulesEvalTest(unittest.TestCase):
    def test_each_fault_starts_where_it_says_and_stays_in_the_usual_range(self):
        for variant in E.VARIANTS:
            rows, start = E.series(1240, variant)
            self.assertEqual((len(rows), rows), (E.RECORDS, E.series(1240, variant)[0]))
            if variant == "clean":
                self.assertIsNone(start)
                continue
            pump = [int(r[1]) for r in rows]
            if variant != "jump":
                self.assertEqual((pump[start - 2], pump[start - 1]), (1, 0) if variant == "leak" else (0, 1))
            self.assertTrue(all(-1 < float(r[2]) < 6 and 18 < float(r[3]) < 32 for r in rows))
        rows, start = E.series(1240, "dead_start")
        self.assertLess(float(rows[start + 14][2]), 1)

    def test_run_summary_markdown_and_main(self):
        cases, wrong = E.run(3)
        self.assertEqual(len(cases), 3 * len(E.VARIANTS))
        self.assertEqual({c["variant"] for c in cases if c["flags"]["rules"]}, set(E.FAULTY))
        self.assertEqual({c["variant"] for c in cases if "rate" in c["kinds"]}, {"jump"})
        self.assertEqual({w["kind"] for w in wrong}, {"range", "rate", "responds"})
        summary = E.summarise(cases, wrong)
        self.assertEqual(summary["wrong_rules"]["n"], 9)
        self.assertIsNone(summary["delays"]["clean"])
        self.assertIn("| leak |", E.markdown(summary, 3))
        self.assertIn("n/a", E.markdown(E.summarise(cases, []), 3))
        for args, check in ((["--groups", "1"], lambda s: self.assertIn("Groups 1240-1240", s)),
                            (["--groups", "1", "--json"], lambda s: self.assertIn("by_variant", json.loads(s)))):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(E.main(args), 0)
            check(out.getvalue())


if __name__ == "__main__":
    unittest.main()
