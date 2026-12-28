# SPDX-License-Identifier: Apache-2.0
"""Change point and slow drift evidence inside the new file (``aegisflow_dr.segments``) and its A20 claims."""
import math
import random
import unittest
from unittest import mock

from aegisflow_dr import segments as G
from aegisflow_dr.baseline import build_baseline
from aegisflow_dr.agents.runtime import Case, run_case

ROWS = 336


def table(values, *, other=None, shuffle=False):
    """Minute readings of temp_c (and flow_lpm when ``other`` is given), optionally written out of time order."""
    lines = []
    for i, v in enumerate(values):
        stamp = "2026-01-%02dT%02d:%02d:00" % (1 + i // 1440, (i // 60) % 24, i % 60)
        lines.append("%s,%.3f" % (stamp, v) + ("" if other is None else ",%.3f" % other[i]))
    if shuffle:
        random.Random(5).shuffle(lines)
    head = "ts,temp_c" + ("" if other is None else ",flow_lpm")
    return ("\n".join([head] + lines) + "\n").encode()


def noise(seed, n=ROWS, sd=1.0):
    rng = random.Random(seed)
    return [20 + rng.gauss(0, sd) for _ in range(n)]


REFERENCES = [table(noise(s)) for s in (1, 2, 3)]
BASELINE = build_baseline(REFERENCES)


def temp(payload, references=REFERENCES, baseline=BASELINE):
    return next(c for c in G.describe(baseline, payload, references)["columns"] if c["column"] == "temp_c")


class Evidence(unittest.TestCase):
    def test_an_offset_inside_the_file_is_located_as_a_step(self):
        for start, size in ((84, 2.0), (168, 1.5), (252, 3.0)):
            values = [v + (size if i >= start else 0) for i, v in enumerate(noise(11))]
            found = temp(table(values))
            change = found["change"]
            self.assertLessEqual(abs(change["record"] - (start + 1)), 10, (start, size, change["record"]))
            self.assertEqual((change["shape"], change["evidence"]), ("step", "strong"))
            self.assertAlmostEqual(change["mean_shift_sd"], size, delta=0.4)
            self.assertEqual(change["before"]["records"][0], 1)
            self.assertEqual(change["after"]["records"][1], ROWS)
            self.assertEqual(found["drift"]["evidence"], "step")  # a step is reported as a change, not as a drift
            self.assertEqual(change["timestamp"][:10], "2026-01-01")

    def test_a_drift_that_starts_inside_the_file_has_no_flat_sides(self):
        for seed in (61, 62, 63):
            values = [v + (4.0 * (i - 168) / (ROWS - 169) if i >= 168 else 0) for i, v in enumerate(noise(seed, sd=0.5))]
            change = temp(table(values))["change"]
            self.assertFalse(change["flat_sides"], (seed, change))
            stepped = [v + (3.0 if i >= 168 else 0) for i, v in enumerate(noise(seed, sd=0.5))]
            self.assertTrue(temp(table(stepped))["change"]["flat_sides"], seed)

    def test_a_slow_drift_is_gradual_and_strong(self):
        values = [v + 3.0 * i / (ROWS - 1) for i, v in enumerate(noise(12))]
        found = temp(table(values))
        self.assertEqual(found["change"]["shape"], "gradual")
        self.assertEqual(found["drift"]["evidence"], "strong")
        self.assertAlmostEqual(found["drift"]["total_sd"], 3.0, delta=0.8)

    def test_healthy_files_and_spikes_give_no_evidence(self):
        for seed in range(20, 40):
            found = temp(table(noise(seed)))
            self.assertNotEqual(found["change"]["evidence"], "strong", seed)
            self.assertNotEqual(found["drift"]["evidence"], "strong", seed)
        spiky = [v + (15 if i in (50, 51, 120, 300) else 0) for i, v in enumerate(noise(13))]
        found = temp(table(spiky))
        self.assertNotEqual(found["change"]["evidence"], "strong")
        self.assertEqual(G.flagged(G.describe(BASELINE, table(spiky), REFERENCES)), [])

    def test_a_change_the_references_also_show_is_within_reference(self):
        stepped = [table([v + (2.0 if i >= 150 else 0) for i, v in enumerate(noise(s))]) for s in (1, 2)]
        baseline = build_baseline(stepped)
        found = temp(table([v + (2.0 if i >= 168 else 0) for i, v in enumerate(noise(14))]), stepped, baseline)
        self.assertEqual(found["change"]["evidence"], "within_reference")
        self.assertGreater(found["change"]["reference_ceiling"], G.CLEAR_STATISTIC)

    def test_without_references_the_evidence_is_unchecked(self):
        values = [v + (2.0 if i >= 168 else 0) for i, v in enumerate(noise(15))]
        found = temp(table(values), ())
        self.assertEqual(found["change"]["evidence"], "unchecked")
        self.assertIsNone(found["change"]["reference_ceiling"])

    def test_short_constant_and_shuffled_series(self):
        described = G.describe(BASELINE, table(noise(16, n=G.MIN_VALUES - 1)), REFERENCES)
        self.assertEqual(described["columns"], [])
        self.assertEqual(described["not_evaluated"], [{"column": "temp_c", "reason": "too_few_values"}])
        flat = [table([20.0] * ROWS)]
        described = G.describe(build_baseline(flat), table(noise(17)), flat)
        self.assertEqual(described["not_evaluated"], [{"column": "temp_c", "reason": "constant_reference"}])
        values = [v + (2.0 if i >= 168 else 0) for i, v in enumerate(noise(18))]
        found = temp(table(values, shuffle=True))
        self.assertEqual(found["order"], "timestamps")  # the split is found in time order, not file order
        self.assertEqual((found["change"]["shape"], found["change"]["evidence"]), ("step", "strong"))
        self.assertEqual(found["change"]["timestamp"][:13], "2026-01-01T02")

    def test_empty_cells_are_skipped_and_records_keep_their_numbers(self):
        payload = table([v + (2.0 if i >= 168 else 0) for i, v in enumerate(noise(19))])
        lines = payload.decode().splitlines()
        lines[1:11] = [line.split(",")[0] + "," for line in lines[1:11]]  # records 1-10 empty
        found = temp(("\n".join(lines) + "\n").encode())
        self.assertEqual(found["values"], ROWS - 10)
        self.assertEqual(found["change"]["before"]["records"][0], 11)
        self.assertLessEqual(abs(found["change"]["record"] - 169), 10)

    def test_the_output_records_its_method_and_thresholds(self):
        described = G.describe(BASELINE, table(noise(21)), REFERENCES)
        self.assertEqual(described["version"], G.VERSION)
        self.assertEqual(described["methods"], {"change": "gaussian_mean_variance_split", "drift": "theil_sen_slope"})
        self.assertEqual(described["thresholds"]["clear_statistic"], 30.0)
        self.assertEqual(described["references"], 3)
        self.assertIn("not a fault determination", described["statement"])

    def test_theil_sen_ignores_a_few_outliers(self):
        line = [0.5 * i for i in range(100)]
        line[10], line[60] = 900.0, -900.0
        self.assertAlmostEqual(G.theil_sen(line), 0.5, places=6)
        self.assertIsNone(G.theil_sen([1.0]))


def cycled(seed, period, amplitude=2.0, noise_sd=0.5, n=ROWS, shift=0.0, start=None):
    rng = random.Random(seed)
    return [20 + amplitude * math.sin(2 * math.pi * i / period) + rng.gauss(0, noise_sd)
            + (shift if start is not None and i >= start else 0.0) for i in range(n)]


class Seasonal(unittest.TestCase):
    def test_offsets_in_cycles_of_several_periods_noise_sizes_and_starts(self):
        misses = []
        for period in (24, 48, 96):
            references = [table(cycled(s, period)) for s in (1, 2)]
            baseline = build_baseline(references)
            for noise_sd in (0.25, 0.5, 1.0):
                for start in (84, 168, 252):
                    for size in (1.0, 2.0, 3.0):
                        values = cycled(start + int(10 * size), period, noise_sd=noise_sd, shift=size, start=start)
                        found = temp(table(values), references, baseline)
                        change = found["change"]
                        self.assertEqual(found["seasonal_period"] and round(found["seasonal_period"]), period)
                        if size >= 4 * noise_sd:  # well above the noise: located within two records, as a step
                            self.assertEqual((change["evidence"], change["shape"]), ("strong", "step"),
                                             (period, noise_sd, start, size))
                            self.assertLessEqual(abs(change["record"] - (start + 1)), 2, (period, noise_sd, start, size))
                            self.assertAlmostEqual(change["mean_shift"], size, delta=0.25)
                        elif change["evidence"] != "strong":
                            misses.append((period, noise_sd, start, size))
        self.assertLessEqual(len(misses), 3, misses)  # near the noise a few offsets stay below the evidence bar

    def test_healthy_cycles_give_no_evidence(self):
        for period in (24, 48, 96):
            references = [table(cycled(s, period)) for s in (1, 2)]
            baseline = build_baseline(references)
            for seed in range(30, 40):
                found = temp(table(cycled(seed, period)), references, baseline)
                # A cycle is only checked in a segment with three periods of it: 96 records does not fit three times in
                # the longer half of a file of 336, so its check reads "not_checked" (a limit written down in segments.py).
                self.assertIn(found["period_check"], ("matches",) if period < 96 else ("matches", "not_checked"), (period, seed))
                self.assertNotIn("strong", (found["change"]["evidence"], found["drift"]["evidence"]), (period, seed))

    def test_a_cycle_other_than_the_references_is_uncertain_not_strong(self):
        references = [table(cycled(s, 24)) for s in (1, 2)]
        baseline = build_baseline(references)
        for seed in range(40, 46):
            for values in (cycled(seed, 32), cycled(seed, 32, shift=2.0, start=168)):
                found = temp(table(values), references, baseline)
                self.assertEqual(found["period_check"], "differs", seed)
                self.assertIn(found["change"]["evidence"], ("uncertain", "insufficient"), seed)
                self.assertNotEqual(found["drift"]["evidence"], "strong", seed)
        flat_refs = [table(noise(s, sd=0.5)) for s in (1, 2)]
        found = temp(table(cycled(47, 24, amplitude=3.0)), flat_refs, build_baseline(flat_refs))
        self.assertEqual(found["period_check"], "new_in_file")
        self.assertIn(found["change"]["evidence"], ("uncertain", "insufficient"))

    def test_missing_and_inserted_records_do_not_shift_the_cycle(self):
        references = [table(cycled(s, 24)) for s in (1, 2)]
        baseline = build_baseline(references)
        rng = random.Random(9)
        for seed in range(50, 56):
            payload = table(cycled(seed, 24)).decode().splitlines()
            holes = [payload[0]] + [line if rng.random() > 0.1 else line.split(",")[0] + "," for line in payload[1:]]
            found = temp(("\n".join(holes) + "\n").encode(), references, baseline)
            self.assertNotEqual(found["change"]["evidence"], "strong", seed)


class AgentClaims(unittest.TestCase):
    def run_sensor(self, payload):
        case = Case(payload, "sensor-case", baseline=BASELINE, as_of="2026-01-02T00:00:00", team="sensor",
                    references=tuple(REFERENCES))
        record = run_case(case, transport="in_process", run_id="run-segments")
        claims = {a["agent_id"]: a["result"]["claims"] for a in record["agents"]}
        return record, claims

    def test_a20_names_the_change_and_the_judge_accepts_it(self):
        values = [v + (2.5 if i >= 168 else 0) for i, v in enumerate(noise(22))]
        record, claims = self.run_sensor(table(values))
        a20 = {c["text_key"]: c["params"] for c in claims["A20"]}
        self.assertEqual(a20["a20.segments"]["changes"], 1)
        self.assertEqual(a20["a20.change_point"]["column"], "temp_c")
        self.assertEqual(a20["a20.change_point"]["shape"], "step")
        self.assertLessEqual(abs(a20["a20.change_point"]["record"] - 169), 10)
        a20_verdicts = [v for v in record["judge"]["verdicts"] if v["agent"] == "A20"]
        self.assertTrue(a20_verdicts)
        self.assertTrue(all(v["verdict"] == "accepted" for v in a20_verdicts), a20_verdicts)

    def test_a20_reports_a_drift_and_nothing_on_a_healthy_file(self):
        values = [v + 3.0 * i / (ROWS - 1) for i, v in enumerate(noise(23))]
        _, claims = self.run_sensor(table(values))
        self.assertIn("a20.drift", [c["text_key"] for c in claims["A20"]])
        _, claims = self.run_sensor(table(noise(24)))
        keys = [c["text_key"] for c in claims["A20"]]
        self.assertNotIn("a20.change_point", keys)
        self.assertNotIn("a20.drift", keys)



class Branches(unittest.TestCase):
    """The small branches of the segment measurement, checked directly."""

    def test_side_bound_needs_three_values_and_spread_in_time(self):
        self.assertEqual(G._side_change_bound([0.0, 1.0], [1.0, 2.0]), 0.0)
        self.assertEqual(G._side_change_bound([1.0, 1.0, 1.0], [1.0, 2.0, 3.0]), 0.0)

    def test_a_singular_cycle_fit_gives_no_split(self):
        rng = random.Random(3)
        xs = [float(i) for i in range(40)]
        found, _, shape, _ = G._measure(xs, [rng.gauss(0, 1) for _ in xs], 1)  # period 1: sin and cos vanish
        self.assertEqual((found, shape), (None, None))
        ref = ("v\n" + "".join("%.3f\n" % rng.gauss(0, 1) for _ in range(200))).encode()
        cur = ("v\n" + "".join("%.3f\n" % rng.gauss(0, 1) for _ in range(100))).encode()
        with mock.patch.object(G, "_period", return_value=1):
            [column] = G.describe(build_baseline([ref]), cur, [ref])["columns"]
        self.assertIsNone(column["change"])  # no time column: the records are the time axis

    def test_one_repeated_time_stamp_falls_back_to_the_records(self):
        header, rows = ["ts", "v"], [["2026-01-01T00:00:00", str(i)] for i in range(5)]
        points, stamps, order, xs = G._series(header, rows, "v", "ts")
        self.assertEqual((order, xs, stamps), ("records", [0.0, 1.0, 2.0, 3.0, 4.0], [None] * 5))

    def test_records_are_placed_in_time_only_when_every_used_one_has_a_stamp(self):
        header, day = ["ts", "v", "w"], "2026-01-01T00:0%d:00"
        rows = [[day % 2, "3", "30"], [day % 0, "1", "10"], ["?", "2", ""], [day % 4, "5", "50"]]
        clock = G._clock(header, rows, "ts")
        self.assertEqual(G._series(header, rows, "v", "ts", clock), ([(0, 3.0), (1, 1.0), (2, 2.0), (3, 5.0)], [None] * 4,
                                                                     "records", [0.0, 1.0, 2.0, 3.0]))
        points, stamps, order, xs = G._series(header, rows, "w", "ts", clock)  # the record without a stamp has no value
        self.assertEqual((points, order, xs), ([(1, 10.0), (0, 30.0), (3, 50.0)], "timestamps", [0.0, 1.0, 2.0]))
        self.assertEqual([s.minute for s in stamps], [0, 2, 4])
        self.assertEqual(G._series(header, rows, "w", "ts"), (points, stamps, order, xs))
        self.assertEqual(G._series(header, rows, "w", None)[2:], ("records", [0.0, 1.0, 3.0]))

    def test_the_times_of_a_file_are_sorted_once_for_all_its_sensors(self):
        payload = table(noise(8), other=noise(9))
        references = [table(noise(s), other=noise(s + 50)) for s in (1, 2, 3)]
        with mock.patch.object(G, "_placed", wraps=G._placed) as placed:
            found = G.describe(build_baseline(references), payload, references)
        self.assertEqual([c["column"] for c in found["columns"]], ["temp_c", "flow_lpm"])
        self.assertEqual(placed.call_count, 4)  # one per file, not one per sensor

    def test_the_joint_fit_stops_after_its_rounds(self):
        xs = [float(i) for i in range(48)]
        values = [math.sin(2 * math.pi * x / 24) + (2.0 if x >= 24 else 0.0) for x in xs]
        self.assertEqual(len(G._joint_flat(xs, values, 24, 24, rounds=1)), 48)

    def test_references_without_the_column_or_too_short_are_left_out(self):
        rng = random.Random(4)
        full = ("ts,v\n" + "".join("2026-01-01T%02d:%02d:00,%.3f\n" % (i // 60, i % 60, rng.gauss(0, 1)) for i in range(200))).encode()
        other = ("ts,w\n" + "".join("2026-01-01T%02d:%02d:00,%.3f\n" % (i // 60, i % 60, rng.gauss(0, 1)) for i in range(200))).encode()
        short = ("ts,v\n" + "".join("2026-01-01T00:%02d:00,%.3f\n" % (i, rng.gauss(0, 1)) for i in range(10))).encode()
        cur = ("ts,v\n" + "".join("2026-01-02T%02d:%02d:00,%.3f\n" % (i // 60, i % 60, rng.gauss(0, 1)) for i in range(120))).encode()
        alone = G.describe(build_baseline([full]), cur, [full])
        mixed = G.describe(build_baseline([full]), cur, [full, other, short])
        self.assertEqual(mixed["columns"], alone["columns"])

if __name__ == "__main__":
    unittest.main()
