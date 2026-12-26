# SPDX-License-Identifier: Apache-2.0
"""Counterfactual evidence (``aegisflow_dr.counterfactual``): the distribution check on parts of the new file."""
import unittest

from aegisflow_dr import baseline, counterfactual as C, counterfactual_eval as E, segments


def case(variant, group=600):
    references, current, column, start = E.scenario(group, variant)
    record = baseline.build_baseline(references)
    return record, current, baseline.compare(record, current), segments.describe(record, current, references), column, start


class ExplainTests(unittest.TestCase):
    def test_outcomes_of_planted_faults(self):
        for variant, outcome in (("offset_late", "from_split"), ("offset_early", "until_split"),
                                 ("offset_step", "throughout"), ("offset_all", "no_change_point")):
            record, current, comparison, described, column, start = case(variant)
            out = C.explain(record, current, comparison, described)
            self.assertEqual((out["version"], out["threshold"], out["min_values"]),
                             (C.VERSION, baseline.PSI_SHIFT, baseline.MIN_VALUES))
            item = next(i for i in out["items"] if i["column"] == column)
            self.assertEqual(item["outcome"], outcome, variant)
            shift = next(f for f in comparison["findings"] if f["check"] == "distribution_shift" and f["column"] == column)
            self.assertEqual(item["psi"], shift["detail"]["psi"])
            if outcome == "no_change_point":
                self.assertEqual([item[k] for k in ("split_record", "before", "after")], [None, None, None])
                continue
            self.assertLessEqual(abs(item["split_record"] - (start + 1)), E.TOLERANCE)
            self.assertEqual(item["before"]["values"] + item["after"]["values"], 400)
            self.assertEqual(item["before"]["passes"], item["before"]["psi"] <= baseline.PSI_SHIFT)

    def test_parts_and_other_checks(self):
        record, current, comparison, described, _, _ = case("clean")
        column = "pressure_kpa"
        self.assertEqual(C.explain(record, current, comparison, described)["items"], [])
        change = {"record": 201, "timestamp": "t", "evidence": "strong"}
        fake = {"findings": [{"check": "empty_rate_change", "column": column, "detail": {}},
                             {"check": "distribution_shift", "column": column, "detail": {"psi": 0.3}}]}
        split = {"columns": [{"column": column, "change": change}]}
        item = C.explain(record, current, fake, split)["items"][0]
        self.assertEqual((item["outcome"], item["split_record"], item["split_timestamp"]), ("neither_part", 201, "t"),
                         "a healthy file passes on both parts")
        early = {"columns": [{"column": column, "change": {**change, "record": 50}}]}
        item = C.explain(record, current, fake, early)["items"][0]
        self.assertEqual((item["outcome"], item["before"]), ("short_part", {"values": 49, "psi": None, "passes": None}))
        weak = {"columns": [{"column": column, "change": {**change, "evidence": "within_reference"}}]}
        self.assertEqual(C.explain(record, current, fake, weak)["items"][0]["outcome"], "no_change_point")
        self.assertEqual(C.explain(record, current, fake, {"columns": []})["items"][0]["outcome"], "no_change_point")
        self.assertEqual(C.OUTCOMES, ("from_split", "until_split", "throughout", "neither_part", "short_part",
                                      "no_change_point"))


if __name__ == "__main__":
    unittest.main()
