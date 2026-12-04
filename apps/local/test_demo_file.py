# SPDX-License-Identifier: Apache-2.0
"""The synthetic demo file in docs/demo: generated exactly by the tool and showing the faults docs/demo.md describes."""
import csv
import io
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import build_demo_file  # noqa: E402
from aegisflow_dr.baseline import build_baseline, compare  # noqa: E402
from aegisflow_dr.hypotheses import investigate  # noqa: E402

REFERENCE = Path(__file__).with_name("examples") / "reference.csv"


class DemoFileTests(unittest.TestCase):
    def test_committed_file_matches_the_generator(self):
        self.assertEqual(build_demo_file.TARGET.read_bytes(), build_demo_file.build())

    def test_every_pressure_is_ten_times_the_healthy_file_and_flow_has_three_spikes(self):
        healthy = list(csv.DictReader(io.StringIO(build_demo_file.SOURCE.read_text(encoding="utf-8"))))
        demo = list(csv.DictReader(io.StringIO(build_demo_file.TARGET.read_text(encoding="utf-8"))))
        self.assertEqual(len(demo), 400)
        self.assertEqual([r["ts"] for r in demo], [r["ts"] for r in healthy])
        for old, new in zip(healthy, demo):
            self.assertAlmostEqual(float(new["pressure_kpa"]), float(old["pressure_kpa"]) * 10, places=3)
            self.assertEqual(new["temp_c"], old["temp_c"])
        changed = [i for i, (old, new) in enumerate(zip(healthy, demo)) if new["flow_lpm"] != old["flow_lpm"]]
        self.assertEqual(changed, [80, 170, 310])
        self.assertEqual([float(demo[i]["flow_lpm"]) for i in changed], [48.0, 52.5, 45.0])

    def test_without_a_check_time_the_unit_change_is_the_supported_explanation(self):
        base = build_baseline([REFERENCE.read_bytes()])
        payload = build_demo_file.TARGET.read_bytes()
        record = investigate(base, payload)
        supported = [(h["mechanism"], h["column"]) for h in record["hypotheses"] if h["status"] == "supported"]
        self.assertEqual(supported, [("unit_change", "pressure_kpa")])
        self.assertEqual([(o["check"], o["column"]) for o in record["observations"]],
                         [("distribution_shift", "pressure_kpa")])
        self.assertEqual(compare(base, payload)["records"], 400)


if __name__ == "__main__":
    unittest.main()
