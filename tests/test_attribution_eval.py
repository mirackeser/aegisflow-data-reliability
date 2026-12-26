# SPDX-License-Identifier: Apache-2.0
"""The attribution measurement (``aegisflow_dr.attribution_eval``): files, scoring and the summary."""
import json
import unittest

from aegisflow_dr import attribution_eval as E, relations_eval as R
from aegisflow_dr.profiling import read_table


def _column(payload, index):
    return [float(row[index]) for row in read_table(payload)[1]]


class FileTests(unittest.TestCase):
    def test_files(self):
        reference, current, changed = E.files(0, "decouple_late")
        self.assertEqual(changed, "pressure_kpa")
        self.assertEqual(reference, R.csv_bytes(R.series(0, "clean", file=0)[0]))
        self.assertEqual(current, R.csv_bytes(R.series(0, "decouple_late")[0]))
        self.assertIsNone(E.files(0, "lag_8")[2])
        clean = R.csv_bytes(R.series(0, "clean")[0])
        _, unit, changed = E.files(0, "unit_pressure")
        self.assertEqual(changed, "pressure_kpa")
        before, after = _column(clean, 2), _column(unit, 2)
        changed_at = [i for i, (a, b) in enumerate(zip(before, after)) if abs(a - b) > 1e-6]
        self.assertTrue(E.STARTS[0] <= changed_at[0] <= E.STARTS[1])
        self.assertAlmostEqual(after[-1], before[-1] * 10, places=1)
        self.assertEqual(_column(unit, 1), _column(clean, 1), "temp is untouched")
        _, noise, changed = E.files(0, "noise_temp")
        self.assertEqual(changed, "temp_c")
        self.assertEqual(_column(noise, 2), _column(clean, 2), "pressure is untouched")
        self.assertEqual(E.files(0, "noise_temp"), E.files(0, "noise_temp"), "the files are reproducible")


class ScoreTests(unittest.TestCase):
    def link(self, sensors=(), flagged=()):
        return {"status": "x", "sensors": [{"sensor": s, "mechanisms": ["m"]} for s in sensors], "flagged": list(flagged)}

    def test_score(self):
        self.assertEqual(E.score("noise_pressure", "pressure_kpa", self.link(["pressure_kpa"])), (True, False))
        self.assertEqual(E.score("noise_pressure", "pressure_kpa", self.link(flagged=["pressure_kpa"])), (True, False))
        self.assertEqual(E.score("noise_pressure", "pressure_kpa", self.link(["temp_c"], ["pressure_kpa"])), (False, True))
        self.assertEqual(E.score("noise_pressure", "pressure_kpa", self.link()), (False, False))
        self.assertEqual(E.score("decouple_all", "pressure_kpa", self.link(flagged=["pressure_kpa"])), (True, False))
        self.assertEqual(E.score("decouple_all", "pressure_kpa", self.link(["pressure_kpa"])), (True, True),
                         "no catalog mechanism describes a decoupling")
        self.assertEqual(E.score("lag_8", None, self.link()), (True, False))
        self.assertEqual(E.score("lag_8", None, self.link(flagged=["temp_c"])), (False, False))


class RunTests(unittest.TestCase):
    def test_run_and_summary(self):
        cases = E.run(groups=1)
        self.assertEqual(len(cases), len(E.VARIANTS))
        summary = E.summarise(cases)
        self.assertEqual((summary["groups"], summary["version"], summary["seed"]), (1, E.VERSION, R.SEED))
        noise = summary["by_variant"]["noise_pressure"]
        self.assertEqual((noise["files"], noise["found"], noise["points"]["hits"]), (1, 1, 1))
        self.assertEqual(summary["wrong"]["hits"], 0)
        text = E.markdown(summary)
        self.assertIn("| noise_pressure | pressure_kpa | 1 | 1 |", text)
        self.assertIn("none (alignment)", text)
        empty = E.summarise([{"group": 0, "variant": v, "found": False, "status": None, "points": False, "wrong": False}
                             for v in E.VARIANTS])
        self.assertIsNone(empty["points"]["rate"])
        self.assertIn("| lag_8 | none (alignment) | 1 | 0 | n/a | n/a | none |", E.markdown(empty))

    def test_main(self):
        out = json.loads(E.main(["--groups", "1", "--seed", "7", "--json"]))
        self.assertEqual((out["groups"], out["seed"]), (1, 7))
        self.assertIn("| Variant |", E.main(["--groups", "1"]))


if __name__ == "__main__":
    unittest.main()
