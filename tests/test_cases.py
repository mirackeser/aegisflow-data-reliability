# SPDX-License-Identifier: Apache-2.0
"""Earlier judged analyses with findings like the current one (``aegisflow_dr.cases``)."""
import unittest

from aegisflow_dr import baseline, cases, hypotheses, hypotheses_eval as he


def judged(signature, *, id="an-1", saved_at="2026-12-01T00:00:00Z", verdict="confirmed", note=""):
    return {"id": id, "saved_at": saved_at, "file": id + ".csv", "signature": signature, "verdict": verdict,
            "note": note}


class SignatureTests(unittest.TestCase):
    def analyse(self, name):
        references, current, as_of, _ = he.scenario(940, name)
        record = baseline.build_baseline(references)
        return baseline.compare(record, current, as_of=as_of), hypotheses.investigate(record, current, as_of=as_of)

    def test_checks_and_supported_mechanisms(self):
        comparison, investigation = self.analyse("unit_change")
        tokens = cases.signature(comparison, investigation)
        self.assertIn("check:distribution_shift@pressure_kpa", tokens)
        self.assertIn("mechanism:unit_change@pressure_kpa", tokens)
        # Refuted and open candidates are not part of what was found.
        self.assertNotIn("mechanism:calibration_offset@pressure_kpa", tokens)
        self.assertEqual(tokens, sorted(tokens))
        self.assertTrue(cases.valid_signature(tokens))
        self.assertEqual(cases.signature(comparison, None), [t for t in tokens if t.startswith("check:")])

    def test_file_level_check_and_clean_file(self):
        self.assertEqual(cases.signature(*self.analyse("partial_load")), ["check:volume_change@*", "mechanism:partial_load@*"])
        self.assertEqual(cases.signature(*self.analyse("clean")), [])

    def test_malformed_tokens_are_left_out(self):
        comparison = {"findings": [{"check": "distribution_shift", "column": "a<b"},
                                   {"check": "distribution_shift", "column": "line 1 temp"}]}
        investigation = {"hypotheses": [{"mechanism": "unit_change", "column": None, "status": "supported"}]}
        self.assertEqual(cases.signature(comparison, investigation),
                         ["check:distribution_shift@line 1 temp", "mechanism:unit_change@*"])

    def test_valid_signature(self):
        self.assertTrue(cases.valid_signature([]))
        for bad in (None, "check:a@b", ["check:a@b", "check:a@b"], ["check:A@b"], ["other:a@b"], [1],
                    ["check:a@x\n"], ["check:a@%d" % i for i in range(cases.MAX_TOKENS + 1)]):
            self.assertFalse(cases.valid_signature(bad), bad)


class RecallTests(unittest.TestCase):
    OWN = ["check:distribution_shift@p", "mechanism:unit_change@p"]

    def test_matches_scores_and_order(self):
        library = [judged(self.OWN, id="an-old", saved_at="2026-12-01T00:00:00Z"),
                   judged(self.OWN, id="an-new", saved_at="2026-12-03T00:00:00Z", verdict="false_alarm", note="setpoint"),
                   judged(self.OWN + ["check:volume@*"], id="an-wide", saved_at="2026-12-04T00:00:00Z"),
                   judged(["check:distribution_shift@p"], id="an-half", verdict="checking"),
                   judged(["check:volume@*"], id="an-none"),
                   judged([], id="an-empty"),
                   judged(self.OWN, id="an-skip")]
        found = cases.recall(self.OWN, library, exclude="an-skip")
        self.assertEqual((found["version"], found["min_score"], found["searched"], found["found"]),
                         (cases.VERSION, cases.MIN_SCORE, 6, 4))
        self.assertEqual([m["id"] for m in found["matches"]], ["an-new", "an-old", "an-wide"])
        self.assertEqual([m["score"] for m in found["matches"]], [1.0, 1.0, 0.67])
        self.assertEqual(found["matches"][0]["note"], "setpoint")
        wide = found["matches"][2]
        self.assertEqual((wide["shared"], wide["only_here"], wide["only_there"]), (self.OWN, [], ["check:volume@*"]))
        # The tally counts every match, also the one past the limit.
        self.assertEqual(found["tally"], {"confirmed": 2, "false_alarm": 1, "checking": 1})
        self.assertEqual(found["signature"], self.OWN)
        self.assertEqual(found["statement"], cases.STATEMENT)

    def test_nothing_to_match(self):
        library = [judged(self.OWN), judged(self.OWN, id="an-2", verdict=None)]
        empty = cases.recall([], library)
        self.assertEqual((empty["searched"], empty["found"], empty["matches"]), (1, 0, []))
        self.assertEqual(empty["tally"], {"confirmed": 0, "false_alarm": 0, "checking": 0})
        self.assertEqual(cases.recall(self.OWN, [])["searched"], 0)


if __name__ == "__main__":
    unittest.main()
