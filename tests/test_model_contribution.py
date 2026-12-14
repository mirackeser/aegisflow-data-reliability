# SPDX-License-Identifier: Apache-2.0
"""What the local model adds (tools/model_contribution.py, docs/evaluation/model-contribution.md)."""
import copy
import importlib.util
from pathlib import Path
import unittest

from aegisflow_dr.agents import agents_eval as ae

_SPEC = importlib.util.spec_from_file_location(
    "model_contribution", Path(__file__).resolve().parents[1] / "tools" / "model_contribution.py")
tool = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(tool)


class ModelContributionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = tool.run(ae.load_recording(ae.PROTOCOLS["2"].recording), groups=[160])

    def test_one_group_matches_the_documented_pattern(self):
        summary = tool.summarise(self.rows)
        self.assertEqual(summary["cases"], 14)
        # The rule-based part is the same without the model; only the approval request for the model's plan differs.
        self.assertEqual(summary["same_rules"]["k"], 14)
        self.assertEqual(summary["accepted_differs"], {"A33": 14})
        self.assertEqual(summary["status_off"], {"completed_with_gaps": 14})
        # The Judge never accepts a model suggestion as a finding.
        self.assertEqual(summary["judge"]["A23"]["accepted"], 0)
        self.assertEqual(summary["judge"]["A29"]["accepted"], 0)

    def test_a_changed_rule_claim_is_noticed(self):
        record = {"agents": [{"agent_id": "A08", "result": {"status": "COMPLETED", "claims": [{"text_key": "x"}]}},
                             {"agent_id": "A23", "result": {"status": "COMPLETED", "claims": []}}],
                  "judge": {"verdicts": [{"agent": "A08", "claim": 0, "verdict": "accepted"},
                                         {"agent": "A33", "claim": 0, "verdict": "accepted"}]}}
        other = copy.deepcopy(record)
        other["agents"][1]["result"]["claims"] = [{"text_key": "a23.suggested"}]
        self.assertEqual(tool.rule_part(record), tool.rule_part(other))  # a model role changed: still the same
        other["agents"][0]["result"]["claims"][0]["text_key"] = "y"
        self.assertNotEqual(tool.rule_part(record), tool.rule_part(other))
        other = copy.deepcopy(record)
        other["judge"]["verdicts"][0]["verdict"] = "rejected"
        self.assertNotEqual(tool.rule_part(record), tool.rule_part(other))
        other = copy.deepcopy(record)
        other["judge"]["verdicts"].pop()
        self.assertEqual(tool.accepted_elsewhere(record, other), ["A33"])

    def test_summary_splits_a23_by_the_loop(self):
        row = lambda scenario, a23, supported, split="heldout": {
            "split": split, "scenario": scenario, "same_rules": True, "accepted_differs": [], "status_on": "completed",
            "status_off": "completed_with_gaps", "a23": a23, "supported": supported, "verdicts": []}
        summary = tool.summarise([row("unit_change", ["unit_change"], ["unit_change"]),
                                  row("stuck_sensor", ["stuck_sensor"], ["noise_increase", "stuck_sensor"]),
                                  row("stuck_sensor", ["noise_increase"], []),
                                  row("clean", None, []), row("unmodelled_amplitude", ["noise_increase"], ["noise_increase"]),
                                  row("unmodelled_sign_flip", ["genuine_change"], ["calibration_offset"])])
        a23 = summary["a23"]["all"]
        self.assertEqual((a23["loop_sole"]["k"], a23["loop_sole"]["n"]), (1, 3))
        self.assertEqual((a23["a23_top1_when_loop_sole"]["k"], a23["a23_top1_when_loop_not_sole"]["k"]), (1, 1))
        self.assertEqual(a23["loop_not_sole_by_scenario"], {"stuck_sensor": 2})
        self.assertEqual(summary["unmodelled"]["all"]["a23_misattributed"]["k"], 1)
        self.assertEqual(summary["unmodelled"]["all"]["loop_misattributed"]["k"], 2)
        self.assertIsNone(tool._rate(0, 0)["low"])


if __name__ == "__main__":
    unittest.main()
