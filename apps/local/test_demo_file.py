# SPDX-License-Identifier: Apache-2.0
"""The synthetic demo file in docs/demo: generated exactly by the tool and showing the faults docs/demo.md describes."""
import csv
import io
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import build_demo_file  # noqa: E402
from aegisflow_dr import rules_eval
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


    def test_the_mid_file_offset_and_clock_shift_files_match_the_generator_and_show_their_change(self):
        from aegisflow_dr import sensor_team
        from aegisflow_dr.profiling import profile_csv
        from aegisflow_dr.segments import describe
        self.assertEqual(build_demo_file.OFFSET_TARGET.read_bytes(), build_demo_file.build_offset())
        reference, shifted = build_demo_file.build_related()
        self.assertEqual((build_demo_file.RELATED_REFERENCE.read_bytes(), build_demo_file.RELATED_SHIFTED.read_bytes()),
                         (reference, shifted))
        offset = build_demo_file.OFFSET_TARGET.read_bytes()
        found = describe(build_baseline([REFERENCE.read_bytes()]), offset, [REFERENCE.read_bytes()])
        change = next(c for c in found["columns"] if c["column"] == "temp_c")["change"]
        self.assertEqual((change["record"], change["evidence"], change["shape"]), (201, "strong", "step"))
        # The clock shift: no fixed check sees it, the lag between the two related sensors does.
        self.assertEqual(compare(build_baseline([reference]), shifted)["findings"], [])
        self.assertEqual(profile_csv(shifted)["findings"], [])
        [pair] = sensor_team.cross_sensor([reference], shifted)["related_pairs"]
        self.assertEqual((pair["a"], pair["b"], pair["reference_lag"], pair["current_lag"], pair["timing_shift"]),
                         ("flow_lpm", "pressure_kpa", 0, build_demo_file.CLOCK_LAG, True))


    def test_the_excel_style_file_is_read_like_the_plain_one_and_only_its_gap_is_a_problem(self):
        from aegisflow_dr.profiling import profile_csv
        from aegisflow_dr.tabular import normalize
        written = build_demo_file.STYLE_TARGET.read_bytes()
        self.assertEqual(written, build_demo_file.build_style())
        read = normalize(written)
        self.assertEqual((read["read_as"]["missing"], read["unread"]), ({"pressure_kpa": 20}, []))
        self.assertTrue(read["read_as"]["dates"] and read["read_as"]["joined"] and read["decimal_comma"])
        base = build_baseline([p.read_bytes() for p in build_demo_file.FIX_TARGETS[:3]])
        self.assertEqual([(f["check"], f["column"]) for f in compare(base, read["csv"])["findings"]],
                         [("empty_rate_change", "pressure_kpa")])
        self.assertEqual([f["check"] for f in profile_csv(read["csv"])["findings"] if f["check"].startswith("timestamp")], [])

    def test_the_weekly_files_drift_slowly_from_the_reference(self):
        weeks = build_demo_file.build_weeks()
        self.assertEqual([t.read_bytes() for t in build_demo_file.WEEK_TARGETS], weeks)
        ref = list(csv.reader(io.StringIO(REFERENCE.read_text("utf-8"))))
        j = ref[0].index("temp_c")
        mean, sd = build_demo_file._mean_sd(ref[1:], j)
        shifts = []
        for data in weeks:
            rows = list(csv.reader(io.StringIO(data.decode())))
            shifts.append(round((build_demo_file._mean_sd(rows[1:], j)[0] - mean) / sd, 2))
            self.assertEqual([r[:j] + r[j + 1:] for r in rows], [r[:j] + r[j + 1:] for r in
                             csv.reader(io.StringIO(build_demo_file.SOURCE.read_text("utf-8")))])  # only temp_c moves
        self.assertEqual(shifts, [0.1, 0.4, 0.7, 1.0, 1.25, 1.5])

    def test_the_cooling_files_break_the_response_rule_and_nothing_a_single_sensor_shows(self):
        files = build_demo_file.build_cooling()
        self.assertEqual([t.read_bytes() for t in build_demo_file.COOLING_TARGETS], files)
        sensors, _, declared = rules_eval.detect(*files)
        self.assertEqual(sensors, set())
        [late] = [f for f in declared if f["kind"] == "responds"]
        self.assertEqual((late["category"], late["first_record"], late["steps"][0]["delay"] > 5), ("temporal", 251, True))

    def test_the_twin_files_tell_a_faulty_sensor_from_a_process_change(self):
        from aegisflow_dr import twin, twin_eval
        files = build_demo_file.build_twin()
        self.assertEqual([t.read_bytes() for t in build_demo_file.TWIN_TARGETS], files)
        self.assertNotIn(build_demo_file.TWIN_GROUP, range(1300, twin_eval.FIRST + twin_eval.GROUPS))
        reference, faulty, process = files
        fault = twin.describe([reference], faulty)
        self.assertEqual(fault["isolated"], "temp_c")
        self.assertEqual({s["sensor"] for s in fault["sensors"] if s["status"] == "departs"}, {"temp_c"})
        self.assertEqual(twin_eval.per_sensor([reference], build_baseline([reference]), set(), faulty), set())
        moved = twin.describe([reference], process)
        self.assertEqual([s["status"] for s in moved["sensors"]], ["agrees", "agrees", "agrees", "no_twin"])

    def test_the_context_files_hold_a_hidden_fault_and_a_healthy_longer_run(self):
        from aegisflow_dr import profiles, twin_eval
        from aegisflow_dr.profiling import profile_csv
        files = build_demo_file.build_context()
        self.assertEqual([t.read_bytes() for t in build_demo_file.CONTEXT_TARGETS], files)
        reference, faulty, mode = files
        base = build_baseline([reference])
        usual = {(f["check"], f["column"]) for f in profile_csv(reference)["findings"]}
        self.assertEqual(twin_eval.per_sensor([reference], base, usual, faulty), set())
        self.assertEqual(twin_eval.per_sensor([reference], base, usual, mode), {"current_a", "state"})
        status = lambda payload: {s["sensor"]: s["status"] for s in profiles.describe([reference], payload)["sensors"]}
        self.assertEqual(status(faulty), {"temp_c": "departs", "current_a": "agrees", "flow_lpm": "no_profile"})
        self.assertEqual(status(mode), {"temp_c": "agrees", "current_a": "agrees", "flow_lpm": "no_profile"})


if __name__ == "__main__":
    unittest.main()
