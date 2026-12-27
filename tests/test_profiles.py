# SPDX-License-Identifier: Apache-2.0
import datetime as dt
import math
import unittest
from random import Random
from unittest import mock

from aegisflow_dr import profiles as P
from aegisflow_dr.pipeline import InputRejected

MONDAY = dt.datetime(2026, 3, 2)


def table(names, rows):
    return ("\n".join([",".join(names)] + [",".join(str(c) for c in r) for r in rows]) + "\n").encode()


def series(begin, count, step, level, seed=0):
    rng = Random(seed)
    times = [begin + i * step for i in range(count)]
    return [(t.isoformat(), "%.4f" % (level(t) + rng.gauss(0, 0.3))) for t in times]


def day(number, level=lambda t: 50 + 3 * math.sin(2 * math.pi * t.hour / 24), hours=24, seed=None):
    rows = series(MONDAY + dt.timedelta(days=number), hours * 6, dt.timedelta(minutes=10), level, number if seed is None else seed)
    return table(("ts", "temp_c"), rows)


def only(result):
    (sensor,) = result["sensors"]
    return sensor


class HourTest(unittest.TestCase):
    def setUp(self):
        self.refs = [day(i) for i in range(4)]

    def test_a_healthy_day_and_a_healthy_night_keep_the_usual_level(self):
        for payload, judged in ((day(7), 144), (day(7, hours=8), 48)):
            sensor = only(P.describe(self.refs, payload))
            self.assertEqual((sensor["status"], sensor["contexts"], sensor["judged"], sensor["unseen"]), ("agrees", ["hour"], judged, {}))
        self.assertGreater(sensor["gains"][0], 0.8)

    def test_an_offset_smaller_than_the_daily_swing_is_found_with_its_direction(self):
        for shift in (1.2, -1.2):
            late = MONDAY + dt.timedelta(days=7, hours=12)
            payload = day(7, lambda t: 50 + 3 * math.sin(2 * math.pi * t.hour / 24) + shift * (t >= late))
            sensor = only(P.describe(self.refs, payload))
            self.assertEqual(sensor["status"], "departs")
            (found,) = sensor["departures"]
            self.assertAlmostEqual(found["gap"], shift, delta=0.4)
            self.assertTrue(73 - 60 < found["first_record"] <= 73 + 30)  # a window is 60 records, moved by 30
            self.assertEqual(found["last_record"], 144)

    def test_a_single_spike_does_not_make_a_departure(self):
        payload = day(7).decode().splitlines()
        payload[70] = payload[70].split(",")[0] + ",500"
        self.assertEqual(only(P.describe(self.refs, "\n".join(payload).encode()))["status"], "agrees")

    def test_the_slot_table_holds_both_sides(self):
        slots = only(P.describe(self.refs, day(7, hours=8)))["slots"]
        self.assertEqual([s["slot"] for s in slots], list(range(24)))
        self.assertEqual([(s["count"], s["now_count"]) for s in (slots[3], slots[20])], [(24, 6), (24, 0)])
        self.assertIsNone(slots[20]["now"])
        self.assertTrue(slots[3]["low"] <= slots[3]["median"] <= slots[3]["high"])

    def test_one_reference_file_is_split_and_a_single_day_shows_no_pattern(self):
        whole = table(("ts", "temp_c"), [r.split(",") for p in self.refs for r in p.decode().splitlines()[1:]])
        self.assertEqual(only(P.describe([whole], day(7)))["contexts"], ["hour"])
        self.assertEqual(only(P.describe(self.refs[:1], day(7)))["reason"], "no_pattern")

    def test_hours_the_references_lack_are_named_and_not_judged(self):
        refs = [day(i, hours=12) for i in range(4)]
        sensor = only(P.describe(refs, day(7)))
        self.assertEqual(sensor["unseen"], {"hour": list(range(12, 24))})
        self.assertEqual((sensor["judged"], sensor["readings"]), (72, 144))
        slot = sensor["slots"][20]
        self.assertEqual((slot["count"], slot["median"], slot["low"], slot["high"]), (0, None, None, None))
        evening = "\n".join([day(7).decode().splitlines()[0]] + day(7).decode().splitlines()[80:]).encode()
        self.assertEqual(only(P.describe(refs, evening))["status"], "not_judged")


class OtherContextsTest(unittest.TestCase):
    def test_a_weekend_and_a_daily_cycle_are_learned_together(self):
        def level(t):
            return 50 + 3 * math.sin(2 * math.pi * t.hour / 24) - 4 * (t.weekday() >= 5)
        refs = [table(("ts", "temp_c"), series(MONDAY + dt.timedelta(days=7 * i), 168, dt.timedelta(hours=1), level, i)) for i in range(3)]
        weekend = MONDAY + dt.timedelta(days=26)
        sensor = only(P.describe(refs, table(("ts", "temp_c"), series(weekend, 48, dt.timedelta(hours=1), level, 9))))
        self.assertEqual((sensor["status"], set(sensor["contexts"])), ("agrees", {"hour", "weekday"}))
        busy = series(weekend, 48, dt.timedelta(hours=1), lambda t: level(t) + 4, 9)
        self.assertEqual(only(P.describe(refs, table(("ts", "temp_c"), busy)))["status"], "departs")

    def test_a_month_needs_two_years(self):
        def year(number):
            return table(("ts", "temp_c"), series(dt.datetime(number, 1, 1), 365, dt.timedelta(days=1),
                                                  lambda t: 50 + 6 * math.sin(2 * math.pi * t.month / 12), number))
        self.assertEqual(only(P.describe([year(2023), year(2024), year(2025)], year(2026)))["contexts"], ["month"])
        self.assertEqual(only(P.describe([year(2024), year(2025)], year(2026)))["reason"], "no_pattern")  # one year predicts the other

    def modes(self, seed, busy=0.5, shift=0.0, names=("idle", "run")):
        rng, state = Random(seed), []
        while len(state) < 200:
            state += [names[rng.random() < busy]] * rng.randint(8, 20)
        return table(("state", "current_a"), [(s, "%.4f" % (5 + 8 * (s == names[1]) + shift + rng.gauss(0, 0.3))) for s in state[:200]])

    def test_an_operating_mode_needs_no_clock(self):
        refs = [self.modes(i) for i in range(3)]
        described = P.describe(refs, self.modes(9, busy=0.95))
        self.assertEqual((described["time_column"], described["modes"]), (None, ["state"]))
        self.assertEqual((only(described)["status"], only(described)["contexts"]), ("agrees", ["mode:state"]))
        self.assertEqual(only(P.describe(refs, self.modes(9, shift=1.5)))["status"], "departs")
        new = only(P.describe(refs, self.modes(9, names=("idle", "boost"))))
        self.assertEqual(new["unseen"], {"mode:state": ["boost"]})

    def test_empty_cells_and_a_missing_mode_are_not_judged(self):
        refs = [self.modes(i) for i in range(3)]
        refs[0] = refs[0].replace(b"\nidle,", b"\n,", 1)  # a reference record without a mode teaches nothing
        lines = self.modes(9).decode().splitlines()
        lines[5], lines[9] = lines[5].split(",")[0] + ",", "," + lines[9].split(",")[1]
        sensor = only(P.describe(refs, "\n".join(lines).encode()))
        self.assertEqual((sensor["readings"], sensor["judged"]), (199, 198))


class LimitsTest(unittest.TestCase):
    def test_reasons_for_no_profile(self):
        self.assertEqual(only(P.describe([day(0, hours=4), day(1, hours=4)], day(7)))["reason"], "too_few_records")
        self.assertEqual(only(P.describe([day(i, lambda t: 50) for i in range(4)], day(7)))["reason"], "no_pattern")
        self.assertEqual(only(P.describe([table(("ts", "temp_c"), [(MONDAY.isoformat(), 5)] * 100)] * 2, day(7)))["reason"], "no_pattern")
        with mock.patch.object(P, "_levels", return_value=[None]):
            self.assertEqual(only(P.describe([day(i) for i in range(4)], day(7)))["reason"], "no_window")

    def test_references_are_needed_and_other_columns_are_left_out(self):
        with self.assertRaises(InputRejected):
            P.describe([], day(0))
        other = day(0).replace(b"temp_c", b"flow")
        self.assertEqual(P.describe([other], day(7))["sensors"], [])
        no_time = P.describe([day(0).replace(b"ts,", b"when,")] * 2, day(7))
        self.assertIsNone(no_time["time_column"])

    def test_many_sensors_are_cut_and_long_files_are_thinned_with_true_record_numbers(self):
        names = ["s%d" % i for i in range(10)]
        wide = table(names, [[i * k % 97 for k in range(1, 11)] for i in range(100)])
        described = P.describe([wide, wide], wide)
        self.assertEqual((len(described["sensors"]), described["cut"]), (P.MAX_SENSORS, 2))
        with mock.patch.object(P, "MAX_ROWS", 72):
            level = lambda t: 50 + 3 * math.sin(2 * math.pi * t.hour / 24) + 2
            described = P.describe([day(i) for i in range(4)], day(7, level))
        self.assertEqual((described["step"], described["records"]), (2, 72))
        self.assertEqual(only(described)["departures"][0]["last_record"], 143)

    def test_a_file_shorter_than_two_windows_departs_only_as_a_whole(self):
        self.assertEqual(P._judge([1.0] * 20, 0.5, 20)[0], "departs")
        self.assertEqual(P._judge([0.1] * 20, 0.5, 20)[0], "agrees")
        self.assertEqual(P._judge([None] * 20, 0.5, 20), ("not_judged", []))
        self.assertEqual(P._judge([0.0] * 60 + [1.0] * 40, 0.5, 20)[1][0][2], 1.0)


if __name__ == "__main__":
    unittest.main()
