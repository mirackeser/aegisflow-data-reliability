# SPDX-License-Identifier: Apache-2.0
"""The counterfactual measurement (``aegisflow_dr.counterfactual_eval``): files, scoring and the summary."""
import json
import unittest

from aegisflow_dr import counterfactual_eval as E
from aegisflow_dr.profiling import read_table


def column(payload, name):
    header, rows = read_table(payload)
    return [float(r[header.index(name)]) for r in rows]


class ScenarioTests(unittest.TestCase):
    def test_variants(self):
        _, clean, none, start = E.scenario(600, "clean")
        self.assertIsNone(none)
        self.assertTrue(E.STARTS[0] <= start <= E.STARTS[1])
        for variant in E.VARIANTS[:-1]:
            references, current, changed, start = E.scenario(600, variant)
            self.assertEqual(len(references), 3)
            self.assertIn(changed, E.COLUMNS)
            # Only the changed column differs from the file the same group gives without a change.
            base = E.scenario(600, "clean")[1]
            for name in E.COLUMNS:
                same = column(current, name) == column(base, name)
                self.assertEqual(same, name != changed, (variant, name))
            before, after = column(base, changed), column(current, changed)
            moved = [j for j, (a, b) in enumerate(zip(before, after)) if abs(a - b) > 1e-6]
            if variant.endswith("_late"):
                self.assertEqual(moved[0], start)
            elif variant == "offset_early":
                self.assertEqual(moved[-1], start - 1)
            else:
                self.assertEqual(len(moved), 400)
        self.assertEqual(E.scenario(600, "noise_late"), E.scenario(600, "noise_late"), "reproducible")


class ScoreTests(unittest.TestCase):
    def test_score(self):
        item = {"column": "a", "outcome": "from_split", "split_record": 205}
        out = {"items": [item, {"column": "b", "outcome": "no_change_point", "split_record": None}]}
        self.assertEqual(E.score("offset_late", "a", 200, out), (True, True, True, 1))
        self.assertEqual(E.score("offset_late", "a", 180, out), (True, True, False, 1))
        self.assertEqual(E.score("offset_early", "a", 200, out), (True, False, True, 1))
        self.assertEqual(E.score("offset_all", "b", 200, out), (True, True, None, 1))
        self.assertEqual(E.score("clean", None, 200, out), (False, False, None, 2))


class RunTests(unittest.TestCase):
    def test_run_and_summary(self):
        summary = E.summarise(E.run(groups=1))
        self.assertEqual((summary["groups"], summary["first"], summary["tolerance"]), (1, E.FIRST, E.TOLERANCE))
        row = summary["by_variant"]["offset_late"]
        self.assertEqual((row["files"], row["scored"], row["expected"]["hits"], row["outcomes"]), (1, 1, 1, {"from_split": 1}))
        self.assertEqual(summary["by_variant"]["clean"]["scored"], 0)
        text = E.markdown(summary)
        self.assertIn("| clean | no finding | 1 | 0 | n/a | n/a | 0 | none |", text)
        self.assertIn("| offset_all | no_change_point | 1 | 1 |", text)

    def test_main(self):
        out = json.loads(E.main(["--groups", "1", "--first", "700", "--json"]))
        self.assertEqual((out["groups"], out["first"]), (1, 700))
        self.assertIn("| Variant |", E.main(["--groups", "1"]))


if __name__ == "__main__":
    unittest.main()
