# SPDX-License-Identifier: Apache-2.0
"""Sensor relationships (``aegisflow_dr.relations``): inferred edges, their stability, breaks and declared rules."""
import math
import random
import unittest

from aegisflow_dr import relations as R
from aegisflow_dr.pipeline import InputRejected


def table(rows=400, *, seed=1, pressure=None, extra=None):
    """Minute readings: temp, pressure following temp (r about 0.99) and an unrelated flow. ``pressure(i, temp, rng)``
    replaces the pressure value; ``extra(i)`` adds columns (a dict of name to text)."""
    rng = random.Random(seed)
    names = None
    lines = []
    for i in range(rows):
        temp = 20 + 2 * math.sin(i / 15) + rng.gauss(0, 0.3)
        value = 100 + 0.8 * (temp - 20) + rng.gauss(0, 0.1)
        if pressure:
            value = pressure(i, temp, rng)
        cells = {"ts": "2026-01-01T%02d:%02d:00" % (i // 60 % 24, i % 60), "temp_c": "%.3f" % temp,
                 "pressure_kpa": "%.3f" % value, "flow_lpm": "%.3f" % (5 + rng.gauss(0, 0.5))}
        cells.update(extra(i) if extra else {})
        names = names or list(cells)
        lines.append(",".join(cells[n] for n in names))
    return ("\n".join([",".join(names)] + lines) + "\n").encode()


REFERENCE = table(seed=1)


def broken_after(start):
    """Pressure no longer follows temp from record ``start + 1`` on; it keeps its own level and spread."""
    return lambda i, temp, rng: (100 + 0.8 * (temp - 20) + rng.gauss(0, 0.1)) if i < start else 100 + rng.gauss(0, 1.3)


class WindowTests(unittest.TestCase):
    def test_windows(self):
        self.assertEqual(R.windows(59), [])
        self.assertEqual(R.windows(60), [(0, 60)])
        self.assertEqual(R.windows(90), [(0, 60), (30, 90)])
        self.assertEqual(R.windows(100), [(0, 60), (30, 90), (40, 100)], "a last window ends at the last record")
        long = R.windows(100000)
        self.assertLessEqual(len(long), R.MAX_WINDOWS)
        self.assertEqual((long[0][1] - long[0][0], long[-1][1]), (1000, 100000))
        fixed = R.windows(100000, 60)
        self.assertLessEqual(len(fixed), R.MAX_WINDOWS)
        self.assertTrue(all(e - s == 60 for s, e in fixed))

    def test_r_and_runs(self):
        xs = [float(i) for i in range(40)]
        self.assertAlmostEqual(R._r(xs, [2 * x for x in xs], 0, 40), 1.0)
        self.assertIsNone(R._r(xs, [1.0] * 40, 0, 40), "a constant side has no correlation")
        self.assertIsNone(R._r(xs, xs, 0, 29), "fewer than 30 values")
        self.assertIsNone(R._r(xs, [None] * 40, 0, 40))
        self.assertEqual(R._runs([True, False, True, True, False, True, True, True]), [(2, 3), (5, 7)])
        self.assertEqual(R._runs([True, False, True]), [], "one window alone is not a break")


class InferredTests(unittest.TestCase):
    def test_healthy_file_keeps_its_relation(self):
        out = R.describe([REFERENCE], table(seed=2))
        self.assertEqual(out["sensors"], ["temp_c", "pressure_kpa", "flow_lpm"])
        [edge] = out["edges"]
        self.assertEqual((edge["a"], edge["b"], edge["source"], edge["sign"]), ("temp_c", "pressure_kpa", "inferred", 1))
        self.assertGreater(edge["r"], 0.95)
        self.assertEqual(edge["stability"], 1.0)
        self.assertTrue(edge["watched"])
        self.assertFalse(edge["broken"])
        self.assertLessEqual(edge["band"][0], edge["median_r"])
        self.assertEqual(edge["provenance"], {"reference_files": 1, "values": 400})
        self.assertEqual((out["findings"], out["insufficient"]), ([], []))
        self.assertIn("not which one causes", out["statement"])
        self.assertEqual(R.describe([REFERENCE], REFERENCE)["findings"], [], "the reference against itself")

    def test_break_inside_the_file_has_its_interval(self):
        out = R.describe([REFERENCE], table(seed=3, pressure=broken_after(200)))
        [finding] = out["findings"]
        self.assertEqual((finding["category"], finding["a"], finding["b"]), ("relationship", "temp_c", "pressure_kpa"))
        [interval] = finding["intervals"]
        self.assertTrue(150 <= interval["first_record"] <= 231, interval)
        self.assertEqual(interval["last_record"], 400)
        self.assertLess(interval["median_r"], 0.5)
        self.assertTrue(out["edges"][0]["broken"])
        self.assertEqual(finding["windows_checked"], 13)

    def test_unrelated_and_unstable_pairs(self):
        # Pressure follows temp in the first half of the reference only: related overall, not stable.
        half = table(seed=4, pressure=broken_after(200))
        out = R.describe([half], table(seed=5, pressure=broken_after(0)))
        [short] = out["insufficient"]
        self.assertEqual(short["reason"], "unstable_in_references")
        self.assertLess(short["stability"], R.STABLE)
        self.assertFalse(out["edges"][0]["watched"])
        self.assertEqual(out["findings"], [], "an edge that wanders in the references is never called broken")
        none = R.describe([table(seed=6, pressure=broken_after(0))], table(seed=7))
        self.assertEqual(none["edges"], [], "pairs not related in the references have no edge")

    def test_too_short_files(self):
        out = R.describe([REFERENCE], table(rows=50, seed=8))
        self.assertEqual(out["insufficient"][0]["reason"], "no_window")
        self.assertEqual(out["findings"], [])
        refs = R.describe([table(rows=50, seed=9)], table(seed=10))
        self.assertIsNone(refs["edges"][0]["stability"])
        self.assertEqual(refs["insufficient"][0]["reason"], "no_window")

    def test_several_references_and_refusal(self):
        out = R.describe([REFERENCE, table(seed=11)], table(seed=12, pressure=broken_after(100)))
        self.assertEqual(out["edges"][0]["provenance"]["reference_files"], 2)
        self.assertEqual(len(out["findings"]), 1)
        with self.assertRaises(InputRejected):
            R.describe([], REFERENCE)


def gated(i):
    return {"supply_c": "%.3f" % (60 + (3 if 100 <= i < 105 else 0)), "return_c": "61.000",
            "pump": "" if i == 7 else ("0" if i < 50 else "1")}


class DeclaredTests(unittest.TestCase):
    RULE = {"supply_c": {"rules": [{"kind": "at_most", "other": "return_c", "tolerance": 0.5,
                                    "when": {"column": "pump", "above": 0}}]}}

    def test_at_most_with_condition(self):
        out = R.describe([REFERENCE], table(seed=13, extra=gated), self.RULE)
        [finding] = out["findings"]
        self.assertEqual(finding["category"], "physical")
        self.assertEqual((finding["first_record"], finding["last_record"], finding["broken"]), (101, 105, 5))
        self.assertEqual(finding["records"], [101, 102, 103, 104, 105])
        self.assertAlmostEqual(finding["largest_excess"], 1.5)
        self.assertEqual(finding["checked"], 350, "records 1-50 have the pump off and are not checked")
        self.assertIsNone(finding["references_broken"], "the references have no such sensors")
        declared = [e for e in out["edges"] if e["source"] == "declared"]
        self.assertEqual(declared, [{"a": "supply_c", "b": "return_c", "source": "declared", "kind": "at_most",
                                     "directed": True, "broken": True, "checked": True}])
        fine = R.describe([table(seed=14, extra=gated)], table(seed=15, extra=lambda i: {**gated(i), "supply_c": "60"}), self.RULE)
        self.assertEqual(fine["findings"], [])
        refs = R.describe([table(seed=14, extra=gated)], table(seed=15, extra=gated), self.RULE)
        self.assertEqual(refs["findings"][0]["references_broken"], 5)

    def test_at_most_without_evidence(self):
        off = R.describe([REFERENCE], table(seed=16, extra=lambda i: {**gated(i), "pump": "0"}), self.RULE)
        self.assertEqual(off["insufficient"][0]["reason"], "no_record_in_condition")
        self.assertEqual(off["findings"], [])
        missing = R.describe([REFERENCE], table(seed=17), self.RULE)
        self.assertEqual(missing["insufficient"][0]["reason"], "missing_sensor")
        self.assertFalse(missing["edges"][-1]["checked"])
        plain = {"supply_c": {"rules": [{"kind": "at_most", "other": "return_c"}]}}
        self.assertEqual(R.describe([REFERENCE], table(seed=18, extra=gated), plain)["findings"][0]["checked"], 400)

    def test_moves_with(self):
        positive = {"temp_c": {"label": "T", "rules": [{"kind": "moves_with", "other": "pressure_kpa", "sign": "positive"}]}}
        self.assertEqual(R.describe([REFERENCE], table(seed=19), positive)["findings"], [])
        inverted = table(seed=20, pressure=lambda i, temp, rng: 100 - 0.8 * (temp - 20) + rng.gauss(0, 0.1))
        [finding] = [f for f in R.describe([REFERENCE], inverted, positive)["findings"] if f["category"] == "declared_relationship"]
        self.assertTrue(finding["references_agree"])
        self.assertEqual(finding["intervals"][0]["first_record"], 1)
        negative = {"temp_c": {"rules": [{"kind": "moves_with", "other": "pressure_kpa", "sign": "negative"}]}}
        [wrong] = [f for f in R.describe([REFERENCE], table(seed=21), negative)["findings"]]
        self.assertFalse(wrong["references_agree"], "the references go the other way: the rule may be wrong")
        flat = table(seed=22, pressure=lambda i, temp, rng: 100.0)
        self.assertIsNone(R.describe([flat], inverted, positive)["findings"][0]["references_agree"])
        missing = {"temp_c": {"rules": [{"kind": "moves_with", "other": "level", "sign": "positive"}]}}
        self.assertEqual(R.describe([REFERENCE], REFERENCE, missing)["insufficient"][0]["reason"], "missing_sensor")
        short = R.describe([REFERENCE], table(rows=50, seed=23), positive)
        self.assertEqual([s["reason"] for s in short["insufficient"]], ["no_window", "no_window"])

    def test_rule_validation(self):
        self.assertEqual(R.rules_from(None), [])
        self.assertEqual(R.rules_from({"a": None, "b": {"label": "x"}}), [])
        self.assertEqual(R.rule("a", {"kind": "at_most", "other": "b"}),
                         {"kind": "at_most", "sensor": "a", "other": "b", "tolerance": 0})
        for bad in ("x", {"kind": "below", "other": "b"}, {"kind": "at_most"}, {"kind": "at_most", "other": " "},
                    {"kind": "at_most", "other": "a"}, {"kind": "at_most", "other": "b" * 121},
                    {"kind": "at_most", "other": "b", "sign": "positive"}, {"kind": "at_most", "other": "b", "tolerance": -1},
                    {"kind": "at_most", "other": "b", "tolerance": "1"}, {"kind": "at_most", "other": "b", "tolerance": math.inf},
                    {"kind": "at_most", "other": "b", "when": "pump"}, {"kind": "at_most", "other": "b", "when": {"column": "p"}},
                    {"kind": "at_most", "other": "b", "when": {"column": " ", "above": 0}},
                    {"kind": "at_most", "other": "b", "when": {"column": "p" * 121, "above": 0}},
                    {"kind": "at_most", "other": "b", "when": {"column": "p", "above": "0"}},
                    {"kind": "at_most", "other": "b", "when": {"column": "p", "above": math.nan}},
                    {"kind": "moves_with", "other": "b"}, {"kind": "moves_with", "other": "b", "sign": "up"},
                    {"kind": "moves_with", "other": "b", "sign": "positive", "tolerance": 1}):
            with self.assertRaises(InputRejected, msg=str(bad)):
                R.rule("a", bad)
        many = {"s%d" % i: {"rules": [{"kind": "at_most", "other": "x"}]} for i in range(R.MAX_RULES + 1)}
        with self.assertRaises(InputRejected):
            R.rules_from(many)


if __name__ == "__main__":
    unittest.main()


class AttributionTests(unittest.TestCase):
    def test_attribute(self):
        described = {"findings": [{"category": "relationship", "a": "t", "b": "p"},
                                  {"category": "physical", "sensor": "s", "other": "r"},
                                  {"category": "declared_relationship", "sensor": "t", "other": "f"},
                                  {"category": "relationship", "a": "x", "b": "y"}]}
        investigation = {"hypotheses": [{"mechanism": "noise_increase", "column": "p", "status": "supported"},
                                        {"mechanism": "unit_change", "column": "p", "status": "supported"},
                                        {"mechanism": "stuck_sensor", "column": "t", "status": "refuted"},
                                        {"mechanism": "partial_load", "column": None, "status": "supported"}],
                         "observations": [{"column": "r"}, {"column": None}]}
        out = R.attribute(described, investigation, ["f"])
        self.assertEqual([o["status"] for o in out], ["sensor", "flagged", "flagged", "between"])
        self.assertEqual(out[0], {"a": "t", "b": "p", "category": "relationship", "status": "sensor",
                                  "sensors": [{"sensor": "p", "mechanisms": ["noise_increase", "unit_change"]}],
                                  "flagged": []})
        self.assertEqual((out[1]["a"], out[1]["b"], out[1]["flagged"]), ("s", "r", ["r"]))
        self.assertEqual(out[2]["flagged"], ["f"], "a strong change point marks a sensor too")
        self.assertEqual(out[3]["sensors"] + out[3]["flagged"], [])
        self.assertEqual(R.attribute({"findings": []}, investigation), [])
        self.assertEqual(R.ATTRIBUTION, ("sensor", "flagged", "between"))
