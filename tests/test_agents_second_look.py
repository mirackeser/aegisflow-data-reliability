# SPDX-License-Identifier: Apache-2.0
"""The relation, twin, context, counterfactual and variation evidence inside a sensor team run (A20, A21, A28, A30)."""
import unittest

from agents_support import context, run

from aegisflow_dr import methods_eval as M, profiles_eval as P
from aegisflow_dr.agents.executors import reasoning
from aegisflow_dr.agents.runtime import Case, run_case
from aegisflow_dr.baseline import build_baseline
from aegisflow_dr.hypotheses import investigate, trace_digest


def completed(agent, ref):
    return {"agent_id": agent, "status": "COMPLETED", "evidence_refs": [ref]}


def team(group, variant):
    refs = M.references("coupled", group)
    columns, sensors, start = M.current("coupled", group, variant, refs)
    payloads = tuple(M.csv_bytes(r, i) for i, r in enumerate(refs))
    record = run_case(Case(M.csv_bytes(columns, M.REFERENCES), "second-look", baseline=build_baseline(list(payloads)), team="sensor",
                           references=payloads), transport="in_process", run_id="run-second-look")
    said = {}
    for agent in record["agents"]:
        for claim in agent["result"]["claims"]:
            said.setdefault(claim["text_key"], []).append(claim["params"])
    return record, said, sensors, start


class TeamRun(unittest.TestCase):
    def assert_judged(self, record):
        verdicts = [v for v in record["judge"]["verdicts"] if v["agent"] in ("A20", "A21", "A28", "A30")]
        self.assertEqual({v["agent"] for v in verdicts}, {"A20", "A21", "A28", "A30"})
        self.assertEqual({v["verdict"] for v in verdicts}, {"accepted"})

    def test_a_process_change_is_not_corrected(self):
        record, said, _, _ = team(1500, "process")
        self.assert_judged(record)
        together = said["a28.twin_together"][0]["columns"]
        self.assertEqual(together, ["current_a", "pressure_kpa", "temp_c"])
        self.assertEqual((said["a21.twin"][0]["agrees"], said["a21.twin"][0]["isolated"]), (3, None))
        self.assertEqual([m["column"] for m in said["a30.manual"] if m["reason"] == "moved_together"], together)
        self.assertNotIn("a30.correction", said)
        pairs = said["a21.cross_sensor"][0]  # humidity goes with the others only by chance: its pairs are not counted
        self.assertEqual((pairs["related"], pairs["unsteady"], pairs["broken"]), (3, 3, 0))
        review = next(a["result"] for a in record["agents"] if a["agent_id"] == "A28")
        self.assertEqual(review["uncertainty"], {"level": "high", "reason": "process_change_possible"})

    def test_a_faulty_sensor_is_confirmed_by_the_twin(self):
        record, said, (sensor,), start = team(1500, "stuck")
        self.assert_judged(record)
        self.assertEqual((said["a21.twin"][0]["isolated"], said["a28.twin_same"]), (sensor, [{"column": sensor}]))
        self.assertNotIn("a28.twin_together", said)

    def test_the_twin_can_point_to_another_sensor_than_the_explanations(self):
        record, said, (sensor,), start = team(1500, "unit")
        self.assert_judged(record)
        self.assertEqual(said["a28.twin_other"], [{"column": sensor, "columns": ["humidity"]}])
        self.assertTrue(all(sensor in (r["a"], r["b"]) and r["record"] <= start + 60 for r in said["a21.relation"]))
        self.assertTrue(said["a21.relation"])

    def test_the_references_own_variation_is_named(self):
        record, said, _, _ = team(1508, "clean")
        self.assert_judged(record)
        self.assertIn("humidity", [c["column"] for c in said["a20.variation"]])


class Context(unittest.TestCase):
    def test_a_sensor_that_leaves_its_usual_level(self):
        refs = [P.make("daily", 1600, i) for i in range(P.REFERENCES["daily"])]
        payloads = tuple(P.csv_bytes(r) for r in refs)
        columns, start = P.current("daily", 1600, "offset_1", refs)
        ctx = context(P.csv_bytes(columns), baseline=build_baseline(list(payloads)), team="sensor", references=payloads)
        (claim,) = [c["params"] for c in run("A20", ctx)["claims"] if c["text_key"] == "a20.context"]
        self.assertEqual((claim["column"], claim["departs"]), ("temp_c", True))
        self.assertGreater(claim["record"], start - P.REFERENCES["daily"] * 10)

    def test_a_shift_at_the_usual_level_of_the_mode(self):
        refs = [P.make("mode", 1601, i) for i in range(5)]
        payloads = tuple(P.csv_bytes(r) for r in refs)
        files = [P.make("mode", 1601, i, part=True) for i in (7, 8)]
        rows = b"".join(P.csv_bytes(f).split(b"\n", 1)[1] for f in files)
        payload = P.csv_bytes(files[0]).split(b"\n", 1)[0] + b"\n" + rows
        ctx = context(payload, baseline=build_baseline(list(payloads)), team="sensor", references=payloads)
        claims = [c["params"] for c in run("A20", ctx)["claims"] if c["text_key"] == "a20.context"]
        self.assertIn({"column": "temp_c", "departs": False, "record": None}, claims)


class Review(unittest.TestCase):
    def test_nothing_is_said_without_a_named_sensor_or_when_the_twin_cannot_tell(self):
        ctx = context(team="sensor")
        refs = M.references("coupled", 1500)
        columns = M.current("coupled", 1500, "stuck", refs)[0]
        base = build_baseline([M.csv_bytes(r, i) for i, r in enumerate(refs)])
        found = investigate(base, M.csv_bytes(columns, M.REFERENCES))
        self.assertEqual(found["trace_sha256"], trace_digest(found))
        for status in ("departs", "no_twin"):
            twins = {"isolated": None, "sensors": [{"sensor": s, "status": status} for s in columns]}
            ctx.prior["A24"] = completed("A24", ctx.evidence.put("investigation", found))
            ctx.prior["A21"] = completed("A21", ctx.evidence.put("sensor_twin", twins))
            result = run("A28", ctx)
            self.assertEqual([c["text_key"] for c in result["claims"]], ["a28.ranking"])
            self.assertNotEqual(result["uncertainty"]["reason"], "process_change_possible")
        for word in ("moved_together", "from_split", "until_split", "throughout"):
            self.assertIn(word, reasoning.CLAIM_WORDS)


if __name__ == "__main__":
    unittest.main()
