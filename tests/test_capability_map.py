# SPDX-License-Identifier: Apache-2.0
import unittest
from pathlib import Path

from aegisflow_dr import capability_map as cm
from aegisflow_dr.execution_view import build_plan


class CapabilityMapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = cm.capability_map()

    def test_all_thirty_six_roles_are_accounted_for_exactly_once(self):
        ids = [r["agent_id"] for r in self.report["roles"]]
        self.assertEqual((len(ids), len(set(ids)), self.report["total"]), (36, 36, 36))
        self.assertEqual(sum(self.report["counts"].values()), 36)
        self.assertEqual(self.report["counts"], {"implemented": 17, "partial": 17, "unavailable": 1, "disabled": 1, "planned": 0})

    def test_only_catalog_roles_are_mapped_and_statuses_are_known(self):
        ids = {r["agent_id"] for r in self.report["roles"]}
        self.assertTrue(set(cm.COVERAGE) <= ids)
        self.assertTrue(all(status in cm.STATUSES for status, _ in cm.COVERAGE.values()))

    def test_every_claimed_implementation_points_at_code_that_exists(self):
        root = Path(__file__).resolve().parents[1]
        for agent_id, (status, anchors) in cm.COVERAGE.items():
            self.assertEqual(bool(anchors), status in ("implemented", "partial"), agent_id)
            for anchor in anchors:
                if anchor.startswith("apps/"):
                    path, name = anchor.split(":")
                    self.assertIn("def " + name.split(".")[-1], (root / path).read_text("utf-8"), anchor)
                else:
                    self.assertTrue(callable(cm.resolve(anchor)), anchor)

    def test_resolve_fails_loudly_for_missing_code(self):
        for anchor in ("aegisflow_dr.pipeline:does_not_exist", "aegisflow_dr.no_such_module:x"):
            with self.assertRaises((AttributeError, ImportError)):
                cm.resolve(anchor)

    def test_unavailable_and_disabled_roles_match_the_execution_plan(self):
        plan = {s["role"]: s for s in build_plan(tools_run=set(), source_failed=False, profiled=False, has_actions=False,
                                                 judge_decision=None, retained=False)}
        for role, (status, _) in cm.COVERAGE.items():
            if status in ("unavailable", "disabled"):
                self.assertEqual(plan[role]["status"], status, role)
        for role in plan:
            self.assertIn(cm.COVERAGE[role][0], ("implemented", "unavailable", "disabled"), role)

    def test_hypothesis_roles_are_partial_and_root_cause_stays_unavailable(self):
        status = {r["agent_id"]: (r["status"], r["implemented_by"]) for r in self.report["roles"]}
        for role in ("A24", "A25", "A28"):
            self.assertEqual(status[role], ("partial", ["aegisflow_dr.hypotheses:investigate"]), role)
        self.assertEqual(status["A23"], ("unavailable", []))

    def test_the_docstring_names_every_role_that_can_ask_the_model(self):
        import re
        from aegisflow_dr.agents.registry import ROLES
        root = Path(__file__).resolve().parents[1] / "src" / "aegisflow_dr" / "agents" / "executors"
        asking = set()
        for path in root.glob("*.py"):
            source = path.read_text("utf-8")
            for function in re.findall(r"def (\w+)\(run\):(?:(?!\ndef ).)*?run\.ask\(", source, flags=re.S):
                asking.update(spec.agent_id for spec in ROLES if spec.executor_ref.split(":")[1] == function)
        model_kinds = {spec.agent_id for spec in ROLES if spec.kind in ("llm", "hybrid")}
        self.assertEqual(asking, model_kinds)
        self.assertEqual(asking, {"A02", "A22", "A23", "A29", "A30"})
        self.assertIn("A02, A22, A23, A29 and A30 can ask the optional local model", " ".join(cm.__doc__.split()))

    def test_names_and_priorities_come_from_the_catalog(self):
        first = self.report["roles"][0]
        self.assertEqual((first["agent_id"], first["name"], first["priority"], first["status"]), ("A01", "Global Supervisor", "P0", "implemented"))


if __name__ == "__main__":
    unittest.main()
