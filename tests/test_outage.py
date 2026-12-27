# SPDX-License-Identifier: Apache-2.0
"""Shared outages (``aegisflow_dr.outage``), their measurement and the demo files."""
from concurrent.futures import ThreadPoolExecutor
import contextlib
import io
import importlib.util
import json
from pathlib import Path
import unittest
from unittest import mock

from agents_support import context, run

from aegisflow_dr import methods_eval as me, outage as O, outage_eval as E
from aegisflow_dr.baseline import build_baseline
from aegisflow_dr.pipeline import InputRejected

ROOT = Path(__file__).resolve().parents[1]
N = 100


def table(clock=True, **gaps):
    """100 records of a, b, c and d; ``gaps`` gives the empty one-based record ranges of a column."""
    lines = [("ts," if clock else "") + "a,b,c,d"]
    for i in range(1, N + 1):
        cells = ["" if any(x <= i <= y for x, y in gaps.get(n, ())) else "%d.%d" % (k + 1, i % 7) for k, n in enumerate("abcd")]
        lines.append(",".join((["2026-01-01T%02d:%02d:00" % divmod(i, 60)] if clock else []) + cells))
    return ("\n".join(lines) + "\n").encode()


BASE = build_baseline([table()])


def seen(**gaps):
    return O.describe(BASE, table(**gaps))


class Describe(unittest.TestCase):
    def test_sensors_that_stop_together_are_one_event(self):
        found = seen(a=[(11, 40)], b=[(11, 40)], c=[(60, 75)])
        self.assertEqual(found["events"], [{"first_record": 11, "last_record": 40, "from": "2026-01-01T00:11:00",
                                            "to": "2026-01-01T00:40:00", "sensors": ["a", "b"], "scope": "some"}])
        self.assertEqual([(i["column"], i["shared"], i["checks"]) for i in found["explained"]],
                         [("a", 30, ["empty_rate_change", "empty_rate"]), ("b", 30, ["empty_rate_change", "empty_rate"])])
        self.assertEqual([(i["column"], i["empty"], i["checks"]) for i in found["own"]], [("c", 16, ["empty_rate_change"])])
        self.assertEqual(found["groups"], [{"sensors": ["a", "b"], "events": [0]}])

    def test_every_sensor_at_once(self):
        found = seen(**{n: [(1, 30)] for n in "abcd"})
        self.assertEqual((found["events"][0]["scope"], found["groups"][0]["sensors"]), ("all", ["a", "b", "c", "d"]))

    def test_a_dead_sensor_is_neither_in_the_event_nor_needed_for_all(self):
        found = seen(a=[(1, N)], b=[(20, 50)], c=[(20, 50)], d=[(20, 50)])
        self.assertEqual((found["events"][0]["sensors"], found["events"][0]["scope"]), (["b", "c", "d"], "all"))
        self.assertEqual([i["column"] for i in found["own"]], ["a"])

    def test_one_record_of_tolerance_and_no_more(self):
        self.assertEqual(seen(a=[(11, 40)], b=[(12, 41)])["events"][0]["last_record"], 41)
        self.assertEqual(seen(a=[(11, 40)], b=[(13, 40)])["event_count"], 0)
        self.assertEqual(seen(a=[(11, 40)], b=[(11, 42)])["event_count"], 0)

    def test_short_silences_do_not_count(self):
        self.assertEqual(seen(a=[(11, 14)], b=[(11, 14)])["event_count"], 0)
        self.assertEqual(seen(a=[(11, 15)], b=[(11, 15)])["event_count"], 1)

    def test_a_sensor_with_a_loss_of_its_own_stays_apart(self):
        found = seen(a=[(11, 40), (60, 85)], b=[(11, 40)], c=[(11, 40)])
        self.assertEqual(found["groups"], [{"sensors": ["b", "c"], "events": [0]}])
        self.assertEqual([(i["column"], i["shared"]) for i in found["own"]], [("a", 30)])

    def test_two_outages_give_two_groups_and_a_lone_column_none(self):
        found = seen(a=[(1, 30)], b=[(1, 30)], c=[(50, 75)], d=[(50, 75)])
        self.assertEqual([g["sensors"] for g in found["groups"]], [["a", "b"], ["c", "d"]])
        lone = seen(a=[(1, 15)], b=[(1, 15), (40, 70)])
        self.assertEqual((lone["event_count"], lone["groups"]), (1, []))

    def test_without_a_time_column_the_records_are_enough(self):
        found = O.describe(build_baseline([table(clock=False)]), table(clock=False, a=[(11, 40)], b=[(11, 40)]))
        self.assertEqual((found["events"][0]["first_record"], found["events"][0]["from"]), (11, None))

    def test_an_unreadable_time_and_other_columns(self):
        raw = table(a=[(11, 40)], b=[(11, 40)]).replace(b"2026-01-01T00:11:00", b"x").replace(b"ts,a,b,c,d", b"ts,a,b,new,d")
        found = O.describe(BASE, raw)
        self.assertEqual((found["events"][0]["from"], found["sensors"]), (None, 3))

    def test_a_baseline_is_needed(self):
        for wrong in (None, {}):
            with self.assertRaises(InputRejected):
                O.describe(wrong, table())


class Team(unittest.TestCase):
    def claims(self, baseline):
        refs = (table(),)
        ctx = context(table(a=[(11, 40)], b=[(11, 40)]), baseline=baseline, team="sensor", references=refs)
        return [c["params"] for c in run("A21", ctx)["claims"] if c["text_key"] == "a21.outage"]

    def test_a21_names_the_shared_outage(self):
        self.assertEqual(self.claims(BASE), [{"columns": ["a", "b"], "sensors": 2, "record": 11, "to": 40}])
        self.assertEqual(self.claims(None), [])


class Measurement(unittest.TestCase):
    def test_the_measured_cases(self):
        cases = {c["variant"]: c for c in E.one(9000)}
        self.assertEqual({v for v, c in cases.items() if not c["right"]}, set())
        self.assertEqual((cases["device"]["cards"], cases["device"]["topics"]), (7, 1))
        self.assertEqual((cases["module_own"]["cards"], cases["module_own"]["topics"]), (3, 2))
        self.assertFalse(any(c["hidden"] for c in cases.values()))

    def test_the_report_has_the_measured_table(self):
        report = (ROOT / "docs" / "evaluation" / "shared-outages.md").read_text(encoding="utf-8")
        summary = {"variants": {v: {"files": 100, "right": 100, "cards": c, "topics": t, "hidden": 0} for v, c, t in (
            ("clean", 0, 0), ("device", 700, 100), ("module", 300, 100), ("jitter", 300, 100), ("module_own", 300, 200),
            ("single", 100, 100), ("separate", 200, 200), ("scattered", 300, 300), ("staggered", 300, 300))}}
        self.assertIn(E.markdown(summary), report)

    def test_the_command_line(self):
        for extra in ([], ["--json"], ["--jobs", "2"]):
            with contextlib.redirect_stdout(io.StringIO()) as out, mock.patch.object(E, "ProcessPoolExecutor", ThreadPoolExecutor):
                E.main(["--groups", "2", *extra])
            text = out.getvalue()
            self.assertIn("device", json.loads(text)["variants"] if "--json" in extra else text)


class Demo(unittest.TestCase):
    def test_the_demo_files_are_the_generated_ones(self):
        spec = importlib.util.spec_from_file_location("build_demo_file", ROOT / "tools" / "build_demo_file.py")
        tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tool)
        reference, new = tool.build_outage()
        self.assertEqual([p.read_bytes() for p in tool.OUTAGE_TARGETS], [reference, new])
        found = O.describe(build_baseline([reference]), new)
        self.assertEqual([len(g["sensors"]) for g in found["groups"]], [7])
        self.assertEqual(me.RECORDS, new.count(b"\n") - 1)


if __name__ == "__main__":
    unittest.main()
