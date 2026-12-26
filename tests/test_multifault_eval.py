# SPDX-License-Identifier: Apache-2.0
"""The multi-fault measurement (``aegisflow_dr.multifault_eval``): cases, injections, scoring and the summary."""
import json
import unittest
from statistics import mean, pstdev

from aegisflow_dr import baseline_eval as be, hypotheses, multifault_eval as E
from aegisflow_dr.profiling import read_table


def _rows(payload):
    return read_table(payload)[1]


def _column(rows, name):
    return [row[E.INDEX[name]] for row in rows]


class CaseTests(unittest.TestCase):
    def test_cases(self):
        cases = E.cases()
        self.assertEqual(len(cases), 1 + 6 + 15 + 3 + 20)
        self.assertEqual(cases[0], ("clean", ()))
        self.assertEqual({kind for kind, _ in cases}, set(E.KINDS))
        self.assertEqual(len({E._name(*case) for case in cases}), len(cases), "every case has its own name")
        self.assertEqual(E._name("same_column", ("a", "b")), "a+b (same column)")

    def test_columns(self):
        for group in range(E.FIRST, E.FIRST + 20):
            pair = E._columns(group, "pair", ("unit_change", "stuck_sensor"))
            self.assertEqual(len(set(pair)), 2)
            self.assertEqual(len(set(E._columns(group, "triple", E.TRIPLES[0]))), 3)
            same = E._columns(group, "same_column", E.SAME_COLUMN[0])
            self.assertEqual(same[0], same[1])
            self.assertEqual(E._columns(group, "pair", ("unit_change", "stuck_sensor")), pair, "the draw is reproducible")

    def test_injections(self):
        group = E.FIRST
        refs, clean, _, truth = E.scenario(group, "clean", ())
        self.assertEqual((len(refs), truth), (be.REFERENCES, set()))
        base = _rows(clean)
        ref_rows = [row for payload in refs for row in _rows(payload)]
        for mechanism in E.MECHANISMS:
            _, payload, as_of, truth = E.scenario(group, "single", (mechanism,))
            ((_, column),) = truth
            before, after = _column(base, column), _column(_rows(payload), column)
            sd = pstdev(float(v) for v in _column(ref_rows, column))
            if mechanism == "unit_change":
                self.assertAlmostEqual(float(after[0]), float(before[0]) * 10, places=2)
            elif mechanism == "calibration_offset":
                self.assertAlmostEqual(mean(map(float, after)) - mean(map(float, before)), E.OFFSET_SD * sd, places=2)
            elif mechanism == "noise_increase":
                self.assertGreater(pstdev(float(a) - float(b) for a, b in zip(after, before)), 2 * sd)
            elif mechanism == "stuck_sensor":
                self.assertEqual(set(after[E.STUCK_FROM:]), {before[E.STUCK_FROM]})
                self.assertEqual(after[:E.STUCK_FROM], before[:E.STUCK_FROM])
            elif mechanism == "field_outage":
                empty = [i for i, v in enumerate(after) if v == ""]
                self.assertEqual(len(empty), E.RUN)
                self.assertEqual(empty, list(range(empty[0], empty[0] + E.RUN)))
                self.assertTrue(E.RUN_STARTS[0] <= empty[0] <= E.RUN_STARTS[1])
            else:
                self.assertEqual(sum(v == "" for v in after), E.LOSSES)
            self.assertTrue(as_of.startswith("2026-"))
        # Two mechanisms on one column act together: empty values stay empty under a unit change.
        _, payload, _, truth = E.scenario(group, "same_column", ("unit_change", "field_outage"))
        (column,) = {c for _, c in truth}
        after = _column(_rows(payload), column)
        self.assertEqual(sum(v == "" for v in after), E.RUN)
        self.assertEqual(len(truth), 2)

    def test_empty_values_stay_empty(self):
        from random import Random
        for mechanism in ("unit_change", "calibration_offset", "noise_increase"):
            rows = [["t0", "1.000", "", "5.000"], ["t1", "2.000", "100.000", "5.000"]]
            E._inject(rows, mechanism, "pressure_kpa", 1.0, Random(1))
            self.assertEqual(rows[0][2], "", mechanism)
            self.assertNotEqual(rows[1][2], "100.000", mechanism)


def _record(hyps, verdict="single_supported"):
    """A minimal investigation record: hypotheses as (mechanism, column, status), ranked in the given order."""
    hypotheses_ = [{"id": "hyp-%d" % i, "mechanism": m, "column": c, "status": s} for i, (m, c, s) in enumerate(hyps, 1)]
    return {"hypotheses": hypotheses_, "ranking": [h["id"] for h in hypotheses_], "verdict": verdict,
            "stop_reason": "resolved", "budget": {"used": 2}}


class ScoreTests(unittest.TestCase):
    def test_both_found(self):
        truth = {("unit_change", "a"), ("stuck_sensor", "b")}
        s = E.score(_record([("unit_change", "a", "supported"), ("stuck_sensor", "b", "supported"),
                             ("genuine_change", "a", "supported")], "multiple_supported"), truth)
        self.assertEqual({m: s[m] for m in E.METRICS}, {"top1": True, "top3": True, "all_found": True, "all_top3": True,
                                                        "wrong_support": False, "abstained": False, "truth_refuted": False})
        self.assertEqual((s["wrong"], s["probes"], s["stop"]), ([], 2, "resolved"))

    def test_wrong_first_and_refuted(self):
        truth = {("unit_change", "a"), ("stuck_sensor", "b")}
        s = E.score(_record([("calibration_offset", "a", "supported"), ("partial_load", None, "supported"),
                             ("noise_increase", "a", "open"), ("unit_change", "a", "supported"),
                             ("stuck_sensor", "b", "refuted")], "multiple_supported"), truth)
        self.assertFalse(s["top1"])
        self.assertFalse(s["top3"], "the true hypothesis is fourth")
        self.assertFalse(s["all_found"])
        self.assertTrue(s["wrong_support"] and s["truth_refuted"])
        self.assertEqual(s["wrong"], ["calibration_offset/a", "partial_load/(no column)"])

    def test_abstained(self):
        s = E.score(_record([("calibration_offset", "a", "refuted"), ("noise_increase", "a", "refuted")], "none_supported"),
                    {("calibration_offset", "a"), ("noise_increase", "a")})
        self.assertTrue(s["abstained"] and s["truth_refuted"])
        self.assertFalse(s["top1"] or s["top3"] or s["all_found"] or s["wrong_support"])
        empty = E.score(_record([], "no_observations"), set())
        self.assertTrue(empty["abstained"])
        self.assertFalse(empty["top1"] or empty["all_found"] or empty["all_top3"])


class RunTests(unittest.TestCase):
    def test_run_summary_and_output(self):
        rows = E.run(groups=1)
        self.assertEqual(len(rows), len(E.cases()) * len(E.BUDGETS))
        summary = E.summarise(rows)
        self.assertEqual((summary["groups"], summary["first_group"], summary["version"]), (1, E.FIRST, E.VERSION))
        default = summary["by_kind"][str(hypotheses.MAX_PROBES_DEFAULT)]
        self.assertEqual(default["clean"]["abstained"]["hits"], 1)
        self.assertEqual(default["clean"]["wrong_support"]["hits"], 0)
        self.assertEqual(default["single"]["all_found"]["n"], 6)
        self.assertEqual(default["pair"]["top1"]["n"], 15)
        self.assertEqual(default["triple"]["top1"]["n"], 20)
        self.assertIn("unit_change+stuck_sensor", summary["by_case"][str(hypotheses.MAX_PROBES_DEFAULT)])
        text = E.markdown(summary)
        self.assertIn("| pair | 6 | 15 |", text)
        self.assertIn("| clean |", text)
        self.assertIn("Pairs on two columns", text)
        self.assertEqual(E._show(E._rate(0, 0)), "n/a")
        self.assertEqual(E._interval(E._rate(0, 0)), "n/a")
        self.assertEqual(E._interval(E._rate(1, 2)), "50.0% [9.4–90.5]")
        self.assertEqual(E._tally([])["probes_max"], 0)
        wrong = dict({m: False for m in E.METRICS}, stop="resolved", probes=3)
        tally = E._tally([dict(wrong, wrong=["b/x"]), dict(wrong, wrong=["a/x", "b/x"])])
        self.assertEqual(tally["wrong_labels"], {"b/x": 2, "a/x": 1})
        self.assertEqual((tally["probes_max"], tally["stops"]), (3, {"resolved": 2}))
        self.assertEqual(E._count(["b", "a", "b"]), {"a": 1, "b": 2})

    def test_main(self):
        out = json.loads(E.main(["--groups", "1", "--first", "500", "--json"]))
        self.assertEqual((out["groups"], out["first_group"]), (1, 500))
        self.assertIn("| Kind | Budget |", E.main(["--groups", "1"]))


if __name__ == "__main__":
    unittest.main()
