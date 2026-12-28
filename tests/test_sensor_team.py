# SPDX-License-Identifier: Apache-2.0
"""The sensor-file duties of the order, log and CDC roles (``aegisflow_dr.sensor_team``) and the sensor team run."""
import math
import random
import unittest
from unittest import mock

from aegisflow_dr import sensor_team as S
from aegisflow_dr.agents import runtime
from aegisflow_dr.agents.executors import resolve
from aegisflow_dr.agents.executors.orchestration import plan_waves, route
from aegisflow_dr.agents.runtime import AGENT_IDS, Budget, Case, run_case
from aegisflow_dr.baseline import build_baseline, compare
from aegisflow_dr.hypotheses import investigate, observations_from
from aegisflow_dr.pipeline import InputRejected
from aegisflow_dr.profiling import profile_csv
from aegisflow_dr.segments import describe

AS_OF = "2026-01-02T02:40:00"


def sensor_csv(rows=300, *, start_hour=20, day=1, scale=1.0, offset=0.0, related=True, seed=7, edit=None):
    """Synthetic minute readings: temp, pressure (related to temp when ``related``) and flow."""
    rng = random.Random(seed)
    lines = ["ts,temp_c,pressure_kpa,flow_lpm"]
    for i in range(rows):
        minute = start_hour * 60 + i
        stamp = "2026-01-%02dT%02d:%02d:00" % (day + minute // 1440, (minute // 60) % 24, minute % 60)
        temp = 20 + 2 * math.sin(i / 15) + rng.gauss(0, 0.3)
        pressure = (100 + 0.8 * (temp - 20) if related else 100) + rng.gauss(0, 0.2)
        cells = [stamp, "%.3f" % (temp + offset), "%.3f" % (pressure * scale), "%.3f" % (5 + rng.gauss(0, 0.5))]
        if edit:
            cells = edit(i, cells)
        lines.append(",".join(cells))
    return ("\n".join(lines) + "\n").encode()


REFERENCE = sensor_csv(day=1, start_hour=0, seed=1)
BASELINE = build_baseline([REFERENCE])


class Duties(unittest.TestCase):
    def test_acquisition(self):
        run = S.acquisition(sensor_csv(rows=5), "ts")
        self.assertEqual((run["records"], run["span_seconds"], run["median_interval_seconds"]), (5, 240.0, 60.0))
        for payload, column in ((sensor_csv(rows=5), None), (b"ts,v\n2026-01-01T00:00:00,1\n", "ts"),
                                (b"ts,v\n2026-01-01T00:00:00Z,1\n2026-01-01T00:01:00,2\n", "ts")):
            with self.assertRaises(InputRejected):
                S.acquisition(payload, column)

    def test_contract_and_error_markers(self):
        def broken(i, cells):
            if i == 3:
                cells[1] = "-9999"
            if i == 4:
                cells[3] = "ERR"
            if i == 5:
                cells[2] = "500"
            return cells
        payload = sensor_csv(edit=broken)
        found = S.contract(BASELINE, payload)
        self.assertEqual({s["column"]: s["outside"] for s in found["sensors"]}, {"flow_lpm": 0, "pressure_kpa": 1, "temp_c": 1})
        self.assertEqual(found["breaches"], 2)
        skewed = {**BASELINE, "numeric": {**BASELINE["numeric"], "gone": {"mean": 1, "sd": 1},
                                          "flow_lpm": {**BASELINE["numeric"]["flow_lpm"], "sd": None}}}
        self.assertEqual([s["column"] for s in S.contract(skewed, b"ts,temp_c,other\n2026-01-01T00:00:00,20,1\n")["sensors"]],
                         ["temp_c"])
        self.assertEqual(S.contract(BASELINE, b"ts,temp_c,other\n2026-01-01T00:00:00,20,1\n")["unexpected"], ["other"])
        markers = S.error_markers(payload)
        self.assertEqual(markers["markers"], 2)
        self.assertEqual({c["column"]: (c["sentinels"], c["error_words"]) for c in markers["columns"]},
                         {"temp_c": (1, 0), "flow_lpm": (0, 1)})

    def test_impact_and_types(self):
        payload = sensor_csv(edit=lambda i, c: c[:3] + ([""] if i < 120 else c[3:]))
        profile = profile_csv(payload)
        observations = observations_from(compare(BASELINE, payload, as_of=AS_OF), profile)
        found = S.impact(observations + [{"check": "volume_change", "column": None}], profile)
        flow = [s for s in found["sensors"] if s["column"] == "flow_lpm"]
        self.assertEqual(flow[0]["flagged"], 120)
        self.assertEqual(found["file_level"], ["volume_change"])
        lone = {"records": 4, "columns": [], "findings": [{"check": "null_rate", "column": "x", "count": 1}]}
        self.assertEqual(S.impact([], lone)["sensors"], [])
        self.assertEqual(S.types(BASELINE, lone)["type_mismatches"], [])
        typed = sensor_csv(edit=lambda i, c: c[:1] + ["x%d" % i] + c[2:])
        result = S.types(BASELINE, profile_csv(typed))
        self.assertEqual(result["role_changes"], [{"column": "temp_c", "baseline": "numeric", "current": "text"}])
        mixed = sensor_csv(edit=lambda i, c: c[:1] + (["bad"] if i == 2 else c[1:2]) + c[2:])
        self.assertEqual(S.types(BASELINE, profile_csv(mixed))["type_mismatches"][0]["column"], "temp_c")

    def test_sql_crosscheck(self):
        payload = sensor_csv(rows=40)
        profile = profile_csv(payload)
        found = S.sql_crosscheck(payload, profile)
        self.assertEqual((found["disagreements"], len(found["sensors"])), ([], 3))
        wrong = {**profile, "columns": [{**c, "mean": 0.0} if c["name"] == "flow_lpm" else c for c in profile["columns"]]}
        self.assertEqual(S.sql_crosscheck(payload, wrong)["disagreements"], ["flow_lpm"])
        text = b"ts,name\n2026-01-01T00:00:00,a\n"
        self.assertEqual(S.sql_crosscheck(text, profile_csv(text))["sensors"], [])

    def test_replay_time_keys_and_completeness(self):
        again = sensor_csv(day=1, start_hour=0, rows=10)
        self.assertEqual(S.replay(BASELINE, again, "ts")["replayed"], 10)
        self.assertEqual(S.replay(BASELINE, sensor_csv(rows=10), "ts")["replayed"], 0)
        odd = {**BASELINE, "references": BASELINE["references"] + [{"first": None, "last": None}]}
        aware = b"ts,v\n2026-01-01T00:00:00Z,1\nnot a time,2\n"
        self.assertEqual(S.replay(odd, aware, "ts"), {"reference_windows": 1, "compared": 0, "replayed": 0, "records": []})
        with self.assertRaises(InputRejected):
            S.replay(BASELINE, again, None)
        holes = sensor_csv(rows=10, edit=lambda i, c: [c[0] if i != 4 else "2026-01-01T20:03:00"] + (c[1:] if i != 6 else ["", c[2], c[3]]))
        keys = S.time_keys(holes, "ts")
        self.assertEqual((keys["shared_timestamps"], keys["max_per_timestamp"], keys["incomplete_records"]), (1, 2, 1))
        with self.assertRaises(InputRejected):
            S.time_keys(holes, None)
        gappy = b"ts,v\n2026-01-01T00:00:00,1\n2026-01-01T00:05:00,2\n"
        self.assertEqual(S.completeness(BASELINE, gappy, "ts")["missing"], 4)
        dense = b"ts,v\n2026-01-01T00:00:00,1\n2026-01-01T00:00:30,2\n2026-01-01T00:01:00,3\n"
        self.assertEqual(S.completeness(BASELINE, dense, "ts")["surplus"], 1)
        with self.assertRaises(InputRejected):
            S.completeness({**BASELINE, "sampling": {"median_interval_seconds": None}}, gappy, "ts")

    def test_cross_sensor(self):
        found = S.cross_sensor([REFERENCE], sensor_csv(related=True))
        pair = found["related_pairs"][0]
        self.assertEqual((pair["a"], pair["b"], pair["broken"]), ("temp_c", "pressure_kpa", False))
        self.assertEqual(S.cross_sensor([REFERENCE], sensor_csv(related=False))["broken"], [["temp_c", "pressure_kpa"]])
        flat = sensor_csv(edit=lambda i, c: c[:2] + ["100.000"] + c[3:])
        self.assertTrue(S.cross_sensor([REFERENCE], flat)["related_pairs"][0]["broken"])  # no spread now: r undefined
        self.assertEqual(S.cross_sensor([REFERENCE], sensor_csv(rows=20))["related_pairs"], [])  # too few values
        with self.assertRaises(InputRejected):
            S.cross_sensor([], REFERENCE)
        with self.assertRaises(InputRejected):
            S.cross_sensor([REFERENCE, b"ts,other\n2026-01-01T00:00:00,1\n"], REFERENCE)

    def test_cross_sensor_reads_each_cell_once_for_all_pairs_and_lags(self):
        with mock.patch.object(S, "_number", wraps=S._number) as read:
            S.cross_sensor([REFERENCE], sensor_csv())
        # 300 records: four columns to find the sensors, then three sensors of the new file, the pooled references and
        # the one reference file. Reading them again for every pair and lag took more than 100,000.
        self.assertLessEqual(read.call_count, 300 * (4 + 3 * 3))
        plain = {"a": ["1", "", "x", "2.5"]}
        self.assertEqual(S._series(plain, "a"), [1.0, None, None, 2.5])
        self.assertEqual(plain, {"a": ["1", "", "x", "2.5"]})

    def test_corrections_sandbox_and_regression(self):
        for payload, operation in ((sensor_csv(scale=10), "divide"), (sensor_csv(offset=3), "subtract")):
            profile = profile_csv(payload)
            evidence = describe(BASELINE, payload, [REFERENCE])
            fix = S.corrections(investigate(BASELINE, payload, as_of=AS_OF), BASELINE, profile, evidence)
            self.assertEqual([(c["operation"], c["from_record"]) for c in fix["corrections"]], [(operation, 1)])
            trial = S.sandbox(BASELINE, payload, fix["corrections"], as_of=AS_OF)
            self.assertEqual(trial["still_flagged"], [])
            self.assertTrue(S.regression(trial, profile)["passed"])
            # Without A20's evidence nothing is corrected automatically: the item goes to a person.
            unproven = S.corrections(investigate(BASELINE, payload, as_of=AS_OF), BASELINE, profile)
            self.assertEqual((unproven["corrections"], [m["reason"] for m in unproven["manual"] if m["reason"] != "not_correctable"]),
                             ([], ["no_change_point_evidence"]))
        record = {"hypotheses": [{"status": "refuted", "column": "temp_c", "mechanism": "unit_change"},
                                 {"status": "supported", "column": "temp_c", "mechanism": "noise_increase"},
                                 {"status": "supported", "column": "temp_c", "mechanism": "unit_change"},
                                 {"status": "supported", "column": "gone", "mechanism": "calibration_offset"}]}
        fix = S.corrections(record, BASELINE, profile_csv(REFERENCE), describe(BASELINE, REFERENCE, [REFERENCE]))
        self.assertEqual((fix["corrections"], [(m["mechanism"], m["reason"]) for m in fix["manual"]]),
                         ([], [("noise_increase", "not_correctable"), ("unit_change", "no_power_of_ten"),
                               ("calibration_offset", "not_correctable")]))
        holes = sensor_csv(offset=3, edit=lambda i, c: c[:1] + ([""] if i == 2 else c[1:2]) + c[2:])
        trial = S.sandbox(BASELINE, holes, [{"column": "temp_c", "operation": "subtract", "value": 3.0},
                                            {"column": "flow_lpm", "operation": "divide", "value": 10.0}], as_of=AS_OF)
        self.assertEqual(trial["still_flagged"], ["flow_lpm"])
        verdict = S.regression(trial, profile_csv(holes))
        self.assertFalse(verdict["passed"])
        self.assertTrue(verdict["new_findings"])
        with self.assertRaises(InputRejected):
            S.sandbox(BASELINE, holes, [])

    def test_an_offset_inside_the_file_is_corrected_only_from_where_it_starts(self):
        for start, size in ((100, 3.0), (150, 3.0), (200, 2.0)):
            def late(i, cells):
                return cells[:1] + ["%.3f" % (float(cells[1]) + (size if i >= start else 0))] + cells[2:]
            payload, original = sensor_csv(edit=late), sensor_csv()
            kept = bytes(payload)
            profile = profile_csv(payload)
            evidence = describe(BASELINE, payload, [REFERENCE])
            fix = S.corrections(investigate(BASELINE, payload, as_of=AS_OF), BASELINE, profile, evidence)
            [item] = fix["corrections"]
            self.assertEqual((item["column"], item["operation"]), ("temp_c", "subtract"))
            self.assertLessEqual(abs(item["from_record"] - (start + 1)), 3, (start, item))
            self.assertAlmostEqual(item["value"], size, delta=0.15)  # the estimate against the planted offset
            fixed = [line.split(",") for line in S._apply(payload, [item]).decode().splitlines()[1:]]
            clean = [line.split(",") for line in original.decode().splitlines()[1:]]
            # Other sensors and the time column are unchanged, and so are the records before the correction starts.
            self.assertEqual([r[:1] + r[2:] for r in fixed], [r[:1] + r[2:] for r in clean])
            self.assertEqual([r[1] for r in fixed[:item["from_record"] - 1]],
                             [line.split(",")[1] for line in payload.decode().splitlines()[1:item["from_record"]]])
            # After the correction the series is back near the healthy one: mean error well under the offset.
            error = [abs(float(a[1]) - float(b[1])) for a, b in zip(fixed, clean)]
            self.assertLess(sum(error) / len(error), 0.1 * size)
            trial = S.sandbox(BASELINE, payload, [item], as_of=AS_OF)
            self.assertEqual((trial["cleared"], trial["still_flagged"]), (["temp_c"], []))
            self.assertFalse(trial["original_changed"])
            self.assertEqual(payload, kept)  # the file handed in is not modified
            self.assertTrue(S.regression(trial, profile)["passed"])

    def test_a_sensor_that_lags_behind_its_partner_is_a_timing_shift(self):
        import math
        import random

        def pair(seed, lag, n=400):
            rng = random.Random(seed)
            base = [math.sin(2 * math.pi * i / 24) + 0.3 * math.sin(2 * math.pi * i / 7) + rng.gauss(0, 0.1)
                    for i in range(n + 40)]
            rows = ["ts,a,b"] + ["2026-01-01T00:00:00+00:00,%.4f,%.4f" % (base[i + 20], 2 * base[i + 20 - lag] + rng.gauss(0, 0.1))
                                 for i in range(n)]
            return ("\n".join(rows) + "\n").encode()
        references = [pair(1, 0), pair(2, 0)]
        for lag in (3, 5, -4):
            found = S.cross_sensor(references, pair(10 + lag, lag))
            [item] = found["related_pairs"]
            self.assertEqual((item["reference_lag"], item["current_lag"], item["timing_shift"]), (0, lag, True), lag)
            self.assertGreater(abs(item["current_r_at_lag"]), abs(item["current_r_at_reference_lag"]) + 0.1)
            self.assertEqual(found["timing_shifts"], [["a", "b"]])
        for seed in (20, 21, 22):  # in step, as in the references
            found = S.cross_sensor(references, pair(seed, 0))
            self.assertEqual((found["timing_shifts"], found["related_pairs"][0]["current_lag"]), ([], 0), seed)
        self.assertEqual(S.cross_sensor(references, pair(30, 1))["timing_shifts"], [])  # one record: below LAG_MIN
        self.assertEqual(found["lag_rule"], {"max_lag": 12, "values": 4000, "min_lag_change": 2, "min_r_gain": 0.1})

    def test_a_chance_relation_is_neither_broken_nor_shifted(self):
        from aegisflow_dr import methods_eval as M
        refs = M.references("coupled", 1500)
        columns = M.current("coupled", 1500, "clean", refs)[0]
        found = S.cross_sensor([M.csv_bytes(r, i) for i, r in enumerate(refs)], M.csv_bytes(columns, M.REFERENCES))
        chance = [p for p in found["related_pairs"] if p["b"] == "humidity"]
        self.assertEqual([p["steady"] for p in chance], [False] * 3)
        self.assertTrue(all(abs(p["current_r"] - p["reference_r"]) >= S.BROKEN for p in chance))
        self.assertEqual((found["broken"], found["timing_shifts"], len(found["unsteady"])), ([], [], 3))
        self.assertTrue(all(p["steady"] for p in found["related_pairs"] if p["b"] != "humidity"))

    def test_a_whole_file_correction_needs_every_quarter_to_agree(self):
        column = {"column": "temp_c", "change": None, "quarter_means": [23.0, 23.1, 22.9, 23.0]}
        evidence = {"columns": [column]}
        self.assertTrue(S._whole_file(evidence, "temp_c", "calibration_offset", 20.0, 23.0))
        for quarters in ([20.0, 23.0, 24.0, 24.0], [20.4, 21.2, 22.0, 22.8], [23.0, 23.0, 23.0, None]):
            self.assertFalse(S._whole_file({"columns": [{**column, "quarter_means": quarters}]}, "temp_c",
                                           "calibration_offset", 20.0, 22.0), quarters)
        self.assertTrue(S._whole_file({"columns": [{**column, "quarter_means": [200, 210, 190, 205]}]}, "temp_c",
                                      "unit_change", 20.0, 201.0))
        self.assertFalse(S._whole_file({"columns": [{**column, "quarter_means": [20, 210, 190, 205]}]}, "temp_c",
                                       "unit_change", 20.0, 156.0))
        self.assertFalse(S._whole_file({"columns": []}, "temp_c", "calibration_offset", 20.0, 23.0))

    def test_a_whole_file_shift_the_quarters_disagree_with_goes_to_a_person(self):
        payload = sensor_csv(offset=3)
        evidence = describe(BASELINE, payload, [REFERENCE])
        temp = next(c for c in evidence["columns"] if c["column"] == "temp_c")
        split = {**evidence, "columns": [{**temp, "change": None, "quarter_means": [20.0, 20.0, 23.0, 23.0]}]}
        fix = S.corrections(investigate(BASELINE, payload, as_of=AS_OF), BASELINE, profile_csv(payload), split)
        self.assertEqual([c for c in fix["corrections"] if c["column"] == "temp_c"], [])
        self.assertIn(("temp_c", "not_whole_file"), [(m["column"], m["reason"]) for m in fix["manual"]])
        self.assertEqual(S._change_of({"columns": []}, "temp_c"), (None, "no_change_point_evidence"))

    def test_an_approved_correction_makes_a_copy_with_its_report(self):
        payload = sensor_csv(offset=3)
        kept = bytes(payload)
        fix = {"column": "temp_c", "operation": "subtract", "value": 3.0, "from_record": 101}
        copy, report = S.corrected_copy(payload, [fix], BASELINE)
        self.assertEqual(payload, kept)
        [entry] = report["corrections"]
        self.assertEqual((entry["from_record"], entry["records_changed"], entry["records_before_unchanged"]), (101, 200, True))
        before, after = entry["corrected_part"]["before"], entry["corrected_part"]["after"]
        self.assertAlmostEqual(before["mean"] - after["mean"], 3.0, places=3)
        self.assertAlmostEqual(before["mean_minus_reference"] - after["mean_minus_reference"], 3.0, places=3)
        self.assertEqual((before["count"], round(before["sd"], 3)), (200, round(after["sd"], 3)))  # a shift keeps the spread
        self.assertEqual((report["other_columns_unchanged"], report["original_changed"]), (True, False))
        self.assertNotEqual(report["copy_sha256"], report["original_sha256"])
        # A unit change divides; without a baseline there is no difference from the reference.
        scaled = sensor_csv(scale=10)
        copy, report = S.corrected_copy(scaled, [{"column": "pressure_kpa", "operation": "divide", "value": 10, "from_record": 1}])
        whole = report["corrections"][0]["whole_column"]
        self.assertAlmostEqual(whole["before"]["mean"] / whole["after"]["mean"], 10.0, places=3)
        self.assertNotIn("mean_minus_reference", whole["after"])
        with self.assertRaises(InputRejected):
            S.corrected_copy(payload, [])
        # Records with no value are not counted; a part with no value at all has no statistics.
        empty = sensor_csv(offset=3, edit=lambda i, cells: cells[:1] + ([""] if i >= 250 else cells[1:2]) + cells[2:])
        _, report = S.corrected_copy(empty, [{**fix, "from_record": 260}], BASELINE)
        entry = report["corrections"][0]
        self.assertEqual((entry["records_changed"], entry["corrected_part"]), (0, {"before": None, "after": None}))
        self.assertEqual(entry["whole_column"]["before"]["count"], 250)

    def test_a_drift_is_never_corrected_automatically(self):
        for size in (2.0, 3.0, 4.0):
            def drift(i, cells):
                return cells[:1] + ["%.3f" % (float(cells[1]) + size * i / 335)] + cells[2:]
            payload = sensor_csv(edit=drift)
            evidence = describe(BASELINE, payload, [REFERENCE])
            fix = S.corrections(investigate(BASELINE, payload, as_of=AS_OF), BASELINE, profile_csv(payload), evidence)
            self.assertEqual([c for c in fix["corrections"] if c["column"] == "temp_c"], [], size)
            self.assertIn(("calibration_offset", "gradual_change"), [(m["mechanism"], m["reason"]) for m in fix["manual"]])

    def test_a30_sends_uncertain_or_gradual_changes_to_a_person(self):
        payload = sensor_csv(offset=3)
        record = investigate(BASELINE, payload, as_of=AS_OF)
        evidence = describe(BASELINE, payload, [REFERENCE])
        temp = next(c for c in evidence["columns"] if c["column"] == "temp_c")
        for value, reason in (("uncertain", "change_point_uncertain"), ("within_reference", "change_point_uncertain"),
                              ("unchecked", "change_point_uncertain")):
            changed = {**evidence, "columns": [{**temp, "change": {**(temp["change"] or {}), "evidence": value,
                                                                   "shape": "step", "flat_sides": True}}]}
            fix = S.corrections(record, BASELINE, profile_csv(payload), changed)
            self.assertEqual(fix["corrections"], [])
            self.assertIn(("calibration_offset", reason), [(m["mechanism"], m["reason"]) for m in fix["manual"]])
        sloped = {**evidence, "columns": [{**temp, "change": {**(temp["change"] or {}), "evidence": "strong",
                                                              "shape": "step", "flat_sides": False}}]}
        fix = S.corrections(record, BASELINE, profile_csv(payload), sloped)  # a step whose later side still drifts
        self.assertIn(("calibration_offset", "gradual_change"), [(m["mechanism"], m["reason"]) for m in fix["manual"]])
        gradual = {**evidence, "columns": [{**temp, "change": {**(temp["change"] or {}), "evidence": "strong",
                                                               "shape": "gradual"}}]}
        fix = S.corrections(record, BASELINE, profile_csv(payload), gradual)
        self.assertIn(("calibration_offset", "gradual_change"), [(m["mechanism"], m["reason"]) for m in fix["manual"]])


def sensor_run(payload, **kwargs):
    kwargs.setdefault("references", (REFERENCE,))
    case = Case(payload, "sensor-case", baseline=kwargs.pop("baseline", BASELINE), as_of=AS_OF, team="sensor",
                references=kwargs.pop("references"))
    return run_case(case, transport="in_process", run_id="run-sensor", **kwargs)


def statuses(record):
    return {a["agent_id"]: (a["result"]["status"], a["result"]["error_code"]) for a in record["agents"]}


class SensorTeam(unittest.TestCase):
    def test_a_unit_change_engages_the_team_and_is_corrected_on_a_copy(self):
        record = sensor_run(sensor_csv(scale=10))
        done = [a for a, (s, _) in statuses(record).items() if s == "COMPLETED"]
        self.assertGreaterEqual(len(done), 33)
        for agent in ("A06", "A07", "A09", "A12", "A13", "A14", "A16", "A17", "A18", "A19", "A21", "A30", "A31", "A32"):
            self.assertIn(agent, done)
        self.assertFalse([v for v in record["judge"]["verdicts"] if v["verdict"] == "rejected"])
        claims = {a["agent_id"]: a["result"]["claims"] for a in record["agents"]}
        self.assertEqual(claims["A31"][0]["params"]["cleared"], ["pressure_kpa"])
        self.assertTrue(claims["A32"][0]["params"]["passed"])
        self.assertEqual((claims["A03"][0]["params"]["count"], claims["A03"][0]["params"]["limit"]), (18, 16))

    def test_error_markers_are_named_per_sensor(self):
        payload = sensor_csv(scale=10, edit=lambda i, c: c[:1] + (["-9999"] if i == 3 else c[1:2]) + c[2:])
        claims = {a["agent_id"]: a["result"]["claims"] for a in sensor_run(payload)["agents"]}
        self.assertEqual([c["params"]["column"] for c in claims["A12"] if c["text_key"] == "a12.column"], ["temp_c"])

    def test_a_healthy_file_and_missing_inputs(self):
        record = sensor_run(sensor_csv(), references=())
        status = statuses(record)
        self.assertEqual(status["A21"], ("SKIPPED", "NOT_SELECTED"))
        for agent in ("A31", "A32"):
            self.assertEqual(status[agent], ("SKIPPED", "NOT_SELECTED"))
        self.assertEqual(status["A06"][0], "COMPLETED")
        noisy = sensor_run(sensor_csv(edit=lambda i, c: c[:1] + ["%.3f" % (float(c[1]) + (4 if i % 2 else -4))] + c[2:]))
        self.assertEqual(statuses(noisy)["A31"], ("SKIPPED", "NOT_SELECTED"))  # no correction applies to noise
        untimed = sensor_run(b"v,w\n" + b"".join(b"%d,%d\n" % (i, i * 2) for i in range(200)), baseline=None)
        self.assertEqual(statuses(untimed)["A07"], ("SKIPPED", "NOT_SELECTED"))

    def test_duties_report_missing_inputs_as_needs_evidence(self):
        from aegisflow_dr.agents.executors import remediation
        with mock.patch.object(S, "acquisition", side_effect=InputRejected("x")), \
                mock.patch.object(S, "cross_sensor", side_effect=InputRejected("x")):
            record = sensor_run(sensor_csv(scale=10))
        self.assertEqual(statuses(record)["A07"], ("NEEDS_EVIDENCE", "SENSOR_CHECK_NOT_APPLICABLE"))
        with mock.patch.object(S, "corrections", side_effect=InputRejected("x")):
            self.assertEqual(statuses(sensor_run(sensor_csv(scale=10)))["A30"],
                             ("NEEDS_EVIDENCE", "SENSOR_CHECK_NOT_APPLICABLE"))
        self.assertTrue(remediation)

    def test_a_failure_is_recovered_before_the_closing_check(self):
        with mock.patch.object(S, "error_markers", side_effect=RuntimeError("boom")):
            record = sensor_run(sensor_csv(scale=10))
        status = statuses(record)
        self.assertEqual(status["A12"], ("FAILED", "TOOL_ERROR"))
        self.assertEqual(status["A06"][0], "COMPLETED")
        self.assertIn("a06.decision", [c["text_key"] for c in record["agents"][AGENT_IDS.index("A06")]["result"]["claims"]])

    def test_executors_without_their_inputs(self):
        def bound(agent, payload, **kwargs):
            from agents_support import run
            from aegisflow_dr.agents.context import AgentContext
            return run(agent, AgentContext(payload, "local", "case-1", team="sensor", **kwargs))
        untimed = b"v,w\n1,2\n3,4\n"
        for agent, payload, kwargs, code in (
                ("A07", untimed, {}, "NO_TIME_COLUMN"), ("A09", REFERENCE, {}, "NO_BASELINE"),
                ("A16", REFERENCE, {}, "NO_BASELINE"), ("A19", REFERENCE, {}, "NO_BASELINE"),
                ("A21", REFERENCE, {}, "NO_REFERENCE_FILES"), ("A17", REFERENCE, {}, "NO_TYPE_SIGNAL"),
                ("A30", REFERENCE, {}, "NO_INVESTIGATION"), ("A31", REFERENCE, {}, "NO_PROPOSAL"),
                ("A32", REFERENCE, {}, "NO_SANDBOX_TRIAL"), ("A18", untimed, {}, "NO_TIME_COLUMN")):
            result = bound(agent, payload, **kwargs)
            self.assertEqual((result["status"], result["error_code"]), ("NEEDS_EVIDENCE", code), agent)
        with mock.patch.object(S, "sandbox", side_effect=InputRejected("x")):
            self.assertTrue(S.sandbox is not None)

    def test_routing_planning_and_limits(self):
        intake = {"time_column": None, "baseline": False, "observations": [], "order_extract": False,
                  "second_order_extract": False, "history": False, "retriever": False, "type_mismatch": False,
                  "role_change": False}
        routing = route(intake, "sensor", False)
        self.assertEqual([s["agent"] for s in routing["selected"]], ["A10", "A12", "A13", "A14"])
        catalog = route(intake)
        self.assertEqual([s["agent"] for s in catalog["selected"]], ["A10"])
        many = ["A%02d" % n for n in range(11, 22)]
        self.assertEqual(sum(len(w) for _, w in plan_waves(many, "c1")), 11)
        self.assertEqual(plan_waves(["A10"] + many, "c1")[0], ("specialists", ["A10"]))
        lowered = Budget(specialists=4)
        record = sensor_run(sensor_csv(scale=10), budget=lowered)
        skipped = [a for a, (s, code) in statuses(record).items() if code == "BUDGET_EXCEEDED"]
        self.assertTrue(skipped)

    def test_context_rejects_a_bad_team_or_references(self):
        from aegisflow_dr.agents.context import AgentContext
        for kwargs in ({"team": "other"}, {"references": [REFERENCE]}, {"references": (b"",)},
                       {"references": (REFERENCE,) * 6}):
            with self.assertRaises(InputRejected):
                AgentContext(REFERENCE, "local", "c1", **kwargs)


if __name__ == "__main__":
    unittest.main()
