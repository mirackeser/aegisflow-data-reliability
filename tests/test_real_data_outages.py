# SPDX-License-Identifier: Apache-2.0
"""tools/real_data_outages.py on generated windows; the real file is never in the repository."""
from pathlib import Path
from random import Random
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import real_data_outages as T  # noqa: E402


class RealDataOutagesTests(unittest.TestCase):
    def test_a_device_outage_is_one_topic_and_single_failures_stay(self):
        rng = Random(1)
        rows = [["2026-%02d-%02dT%02d:00:00" % (1 + i // 672, 1 + i % 672 // 24, i % 24)]
                + ["%.2f" % rng.gauss(10, 1) for _ in T.NAMES] for i in range(2 * T.WINDOW)]
        for row in rows[T.WINDOW + 5:T.WINDOW + 85]:
            row[1:10] = [""] * 9
        found = T.measure(rows)
        self.assertEqual((found["windows"], found["cards"], found["topics"], found["with_event"], found["grouped"]), (1, 9, 1, 1, 1))
        self.assertEqual(found["planted"], {"faults": 4, "flagged": 4, "hidden": 0})


if __name__ == "__main__":
    unittest.main()
