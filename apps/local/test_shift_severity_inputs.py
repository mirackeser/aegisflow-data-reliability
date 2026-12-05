# SPDX-License-Identifier: Apache-2.0
"""The review's case for "a distribution shift outside the reference range is a problem", on the engine side.

The analysis page (sensor.js ``saShiftSevere``) puts a distribution shift under "Problems" when the column's mean moved
more than the reference column's whole observed range (max − min). That needs two engine outputs: ``min``/``max`` per
numeric column in the reference profile and ``baseline_mean``/``current_mean`` in each distribution-shift finding. This
test builds the review's synthetic files (temperature about 20, sd 0.5; flow about 5, sd 1; 1000 rows) and checks
that the swapped and halved files give shifts above that line and the healthy file gives none. The page's rule itself
is tested in test_sensor.cjs."""
import random
import unittest

from aegisflow_dr.baseline import build_baseline, compare
from aegisflow_dr.profiling import profile_csv


def _csv(rows):
    lines = ["ts,temp,flow"] + ["2026-01-01T%02d:%02d:00,%.3f,%.3f" % (i // 60, i % 60, a, b) for i, (a, b) in enumerate(rows)]
    return ("\n".join(lines) + "\n").encode()


def _shift_ratios(base, ranges, payload):
    out = {}
    for finding in compare(base, payload)["findings"]:
        if finding["check"] == "distribution_shift":
            d = finding["detail"]
            out[finding["column"]] = abs(d["current_mean"] - d["baseline_mean"]) / ranges[finding["column"]]
    return out


class ShiftSeverityInputTests(unittest.TestCase):
    def setUp(self):
        r = random.Random(7)
        reference = [(r.gauss(20, 0.5), r.gauss(5, 1)) for _ in range(1000)]
        self.new = [(r.gauss(20, 0.5), r.gauss(5, 1)) for _ in range(1000)]
        self.base = build_baseline([_csv(reference)])
        columns = {c["name"]: c for c in profile_csv(_csv(reference))["columns"]}
        self.ranges = {name: c["max"] - c["min"] for name, c in columns.items() if c["role"] == "numeric"}

    def test_swapped_columns_shift_more_than_the_reference_range(self):
        ratios = _shift_ratios(self.base, self.ranges, _csv([(b, a) for a, b in self.new]))
        self.assertEqual(sorted(ratios), ["flow", "temp"])
        self.assertTrue(all(v > 1 for v in ratios.values()), ratios)

    def test_halved_temperature_shifts_more_than_the_reference_range(self):
        ratios = _shift_ratios(self.base, self.ranges, _csv([(a * 0.5, b) for a, b in self.new]))
        self.assertEqual(list(ratios), ["temp"])
        self.assertGreater(ratios["temp"], 1)

    def test_a_healthy_file_has_no_shift(self):
        self.assertEqual(_shift_ratios(self.base, self.ranges, _csv(self.new)), {})


if __name__ == "__main__":
    unittest.main()
