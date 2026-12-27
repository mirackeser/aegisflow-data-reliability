# SPDX-License-Identifier: Apache-2.0
import contextlib
import io
import json
import unittest

from aegisflow_dr import forecast, forecast_eval as E


class ForecastEvalTest(unittest.TestCase):
    def test_levels_follow_their_setting(self):
        self.assertEqual(E.levels(1100, "fast"), E.levels(1100, "fast"))
        for setting in E.SETTINGS:
            self.assertEqual(len(E.levels(1100, setting)), E.FILES)
        self.assertGreater(E.levels(1100, "fast")[-1], 4)
        self.assertLess(max(abs(v) for v in E.levels(1100, "steady")), 0.6)
        step = E.levels(1100, "step")
        self.assertGreater(min(step[E.STEP_AT - 1:]) - max(step[:E.STEP_AT - 1]), 0.5)

    def test_distances_read_back_the_planted_level(self):
        for got, level in zip(E.distances(1100, "slow"), E.levels(1100, "slow")):
            self.assertAlmostEqual(got, level, delta=0.1)

    def test_moments_compare_with_the_files_that_follow(self):
        line = [0.1 + 0.3 * k for k in range(E.FILES)]
        rows = E.moments(line)
        self.assertEqual([r["file"] for r in rows], list(range(forecast.MIN_POINTS, E.FILES - forecast.HORIZON + 1)))
        first = rows[0]  # five files, the last at 1.3: 1.6, 1.9, 2.2
        self.assertEqual((first["said"], first["crossed"], first["in_range"], first["off"], first["inside"]),
                         (True, 3, True, 0, True))
        self.assertLess(first["error"], first["error_last"])
        self.assertFalse(rows[-1]["open"])
        flat = E.moments(line[:5] + [1.3] * (E.FILES - 5))[0]
        self.assertEqual((flat["said"], flat["crossed"], flat["in_range"], flat["off"], flat["inside"]),
                         (True, None, False, None, False))
        self.assertFalse(E.moments([0.0] * E.FILES)[0]["projected"])

    def test_run_summary_markdown_and_main(self):
        rows = E.run(2)
        self.assertEqual(len(rows), 2 * len(E.SETTINGS) * 5)
        summary = E.summarise(rows)
        self.assertEqual(summary["steady"]["projected"]["n"], 10)
        text = E.markdown(summary, 2)
        self.assertIn("Groups 1100-1101", text)
        self.assertIn("n/a", text)
        for args, check in ((["--groups", "1"], lambda s: self.assertIn("| fast |", s)),
                            (["--groups", "1", "--json"], lambda s: self.assertIn("fast", json.loads(s)))):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(E.main(args), 0)
            check(out.getvalue())


if __name__ == "__main__":
    unittest.main()
