# SPDX-License-Identifier: Apache-2.0
"""The references' own variation (``aegisflow_dr.variation``) and its measurement."""
import contextlib
import io
import json
import unittest
from random import Random
from unittest import mock

from aegisflow_dr import baseline as B, sensor_team, variation as V, variation_eval as E
from aegisflow_dr.pipeline import InputRejected


def file(level, rows=200, seed=0, column="a"):
    rng = Random("%s:%s" % (level, seed))
    return ("%s\n" % column + "\n".join("%.4f" % (level + rng.gauss(0, 1)) for _ in range(rows)) + "\n").encode()


def described(references, current):
    return V.describe(references, B.compare(B.build_baseline(references), current))


class DescribeTest(unittest.TestCase):
    def test_references_that_wander_explain_a_shift_and_steady_ones_do_not(self):
        wandering, steady = [file(v) for v in (0, 1.5, 3)], [file(0, seed=i) for i in range(3)]
        item = described(wandering, file(3.2, seed=9))["items"][0]
        self.assertEqual((item["column"], item["status"], len(item["between"])), ("a", "within_references", 3))
        self.assertEqual(item["ceiling"], max(item["between"]))
        self.assertGreater(item["ceiling"], B.PSI_SHIFT)
        item = described(steady, file(1.5, seed=9))["items"][0]
        self.assertEqual(item["status"], "above_references")
        self.assertLess(item["ceiling"], B.PSI_SHIFT)
        self.assertEqual(described(steady, file(0, seed=9))["items"], [])

    def test_each_reference_is_compared_with_the_others_by_the_rule_of_the_finding(self):
        references = [file(v) for v in (0, 1, 2)]
        between = described(references, file(5))["items"][0]["between"]
        for i, value in enumerate(between):
            others = B.build_baseline([r for j, r in enumerate(references) if j != i])
            self.assertAlmostEqual(value, B.compare(others, references[i])["measurements"]["psi"]["a"], places=5)

    def test_the_margin_is_inclusive(self):
        references = [file(v) for v in (0, 1, 2)]
        with mock.patch.object(V, "_between", return_value=[0.1, 0.4]):
            for psi, status in ((0.6, "within_references"), (0.61, "above_references")):
                finding = {"check": "distribution_shift", "column": "a", "detail": {"psi": psi}}
                self.assertEqual(V.describe(references, {"findings": [finding]})["items"][0]["status"], status)

    def test_too_few_references_give_no_ceiling(self):
        for references in ([file(0), file(2)], [file(0), file(2), file(1, rows=B.MIN_VALUES - 1)]):
            item = described(references, file(9))["items"][0]
            self.assertEqual((item["status"], item["between"], item["ceiling"]), ("too_few_references", [], None))
        finding = {"check": "distribution_shift", "column": "a", "detail": {"psi": 1.0}}
        item = V.describe([file(0), file(1), file(2, column="b")], {"findings": [finding]})["items"][0]
        self.assertEqual(item["status"], "too_few_references", "a file without the column does not count")
        with self.assertRaises(InputRejected):
            V.describe([], {"findings": []})

    def test_other_findings_are_left_alone(self):
        finding = {"check": "empty_rate_change", "column": "a", "detail": {}}
        self.assertEqual(V.describe([file(0)] * 3, {"findings": [finding]})["items"], [])

    def test_only_a_lone_distribution_shift_is_usual(self):
        items = {"items": [{"column": c, "status": s} for c, s in (("a", "within_references"), ("b", "within_references"),
                                                                    ("c", "above_references"), ("d", "within_references"))]}
        evidence = {"a": ["distribution_shift"], "b": ["distribution_shift", "change"], "c": ["distribution_shift"]}
        self.assertEqual(V.usual(items, evidence), ["a", "d"])


class CorrectionTest(unittest.TestCase):
    def test_a_sensor_that_moved_with_the_others_goes_to_a_person(self):
        investigation = {"hypotheses": [{"status": "supported", "column": "a", "mechanism": "calibration_offset"}]}
        base, profile = {"numeric": {"a": {"mean": 10.0}}}, {"columns": [{"name": "a", "mean": 12.0}]}
        with mock.patch.object(sensor_team, "_change_of", return_value=(None, None)), \
                mock.patch.object(sensor_team, "_whole_file", return_value=True):
            self.assertEqual(len(sensor_team.corrections(investigation, base, profile)["corrections"]), 1)
            out = sensor_team.corrections(investigation, base, profile, None, ["a"])
        self.assertEqual(out, {"corrections": [], "manual": [{"column": "a", "mechanism": "calibration_offset",
                                                              "reason": "moved_together"}]})


class MeasurementTest(unittest.TestCase):
    def test_a_small_run_is_scored_and_printed(self):
        worlds = {"coupled": ("clean", "process", "unit")}
        with mock.patch.dict(E.me.WORLDS, worlds, clear=True):
            cases = E.run(1, first=9000)
            self.assertEqual([c["variant"] for c in cases], list(worlds["coupled"]))
            for case in cases:
                self.assertLessEqual(set(case["named"]["variation"]), set(case["named"]["full"]))
            pool = mock.MagicMock()
            pool.return_value.__enter__.return_value.map = lambda fn, items: [fn(i) for i in items]
            with mock.patch.object(E, "ProcessPoolExecutor", pool):
                self.assertEqual(E.run(1, first=9000, jobs=2), cases)
                self.assertEqual(E.run_proposals(1, first=9000, jobs=2), E.run_proposals(1, first=9000))
                self.assertEqual(E.run_pairs(1, first=9000, jobs=2), E.run_pairs(1, first=9000))
            for flags in ([], ["--json"]):
                out = io.StringIO()
                with contextlib.redirect_stdout(out), mock.patch.object(E, "run", return_value=cases):
                    self.assertEqual(E.main(["--groups", "1", "--fix-groups", "1", "--pair-groups", "1", *flags]), 0)
                if flags:
                    self.assertEqual(json.loads(out.getvalue())["systems"]["full"]["found"]["n"], 1)
                else:
                    self.assertIn("| variation | ", out.getvalue())

    def test_the_summary_counts_lost_faults_and_wrong_notes(self):
        def case(variant, sensors, full, kept):
            return {"variant": variant, "sensors": sensors, "named": {"full": full, "variation": kept},
                    "found": {"full": bool(set(full) & set(sensors)), "variation": bool(set(kept) & set(sensors))}}
        summary = E.summarise([case("clean", [], ["h"], []), case("process", [], ["h"], ["h"]),
                               case("offset", ["a"], ["a", "h"], ["a"]), case("offset", ["a"], ["a"], [])])
        full, after = summary["systems"]["full"], summary["systems"]["variation"]
        self.assertEqual([full[k]["hits"] for k in ("found", "exact", "clean", "process")], [2, 1, 1, 1])
        self.assertEqual([after[k]["hits"] for k in ("found", "exact", "clean", "process")], [1, 1, 0, 1])
        self.assertEqual((summary["lost"], summary["wrong_note"]["hits"]), ({"offset": 1}, 1))
        fixes = E.summarise_proposals([("process", [], ["a"], []), ("offset", ["a"], ["a"], ["a"]), ("unit", ["a"], ["a", "b"], [])])
        self.assertEqual((fixes["process"]["without"]["healthy"]["hits"], fixes["process"]["with"]["healthy"]["hits"]), (1, 0))
        self.assertEqual((fixes["unit"]["without"]["healthy"]["hits"], fixes["offset"]["with"]["faulty"]["hits"]), (1, 1))
        self.assertIn("Faults no longer found, by kind: offset 1.", E.markdown(summary, fixes, {}, 1))


if __name__ == "__main__":
    unittest.main()
