# SPDX-License-Identifier: Apache-2.0
"""The size of a correction, asked of the other sensors (aegisflow_dr.twin_fix), and its measurement."""
from concurrent.futures import ThreadPoolExecutor
import contextlib
import importlib.util
import io
import json
from pathlib import Path
from random import Random
import unittest
from unittest import mock

from test_agents_second_look import team

from aegisflow_dr import correction_eval as E, twin_fix as F

SIZE = 2.0


def table(seed, change=lambda i, name, v: v, n=300):
    """Three sensors on one moving load; ``change`` alters a value."""
    rng, load, lines = Random(seed), 0.0, ["ts,a,b,c,alone"]
    for i in range(n):
        load = 0.95 * load + rng.gauss(0, 0.3)
        values = {name: 10 + load + rng.gauss(0, 0.05) for name in "abc"}
        cells = [change(i, name, v) for name, v in values.items()] + [rng.gauss(5, 1)]
        lines.append(",".join(["2026-01-%02dT%02d:%02d:00" % (1 + i // 1440, i // 60 % 24, i % 60)] + ["" if v is None else "%.4f" % v for v in cells]))
    return ("\n".join(lines) + "\n").encode()


REFERENCES = [table(s) for s in (1, 2, 3)]


def offset(i, name, v):
    return v + SIZE if name == "a" and i >= 150 else v


def hypotheses(*columns, mechanism="calibration_offset"):
    return {"hypotheses": [{"status": "supported", "column": c, "mechanism": mechanism} for c in columns]}


def proposal(column="a", value=SIZE, first=151, operation="subtract"):
    return {"column": column, "mechanism": "calibration_offset" if operation == "subtract" else "unit_change",
            "operation": operation, "value": value, "from_record": first}


def twins(isolated=None):
    return {"isolated": isolated, "sensors": []}


class StepTest(unittest.TestCase):
    def test_an_offset_is_found_although_the_level_moves(self):
        step = F.Gaps(REFERENCES, table(9, offset)).step("a")
        self.assertAlmostEqual(step["value"], SIZE, delta=0.05)
        self.assertLessEqual(abs(step["from_record"] - 151), 1)

    def test_no_step_for_a_healthy_sensor_a_drift_or_a_sensor_without_a_twin(self):
        self.assertIsNone(F.Gaps(REFERENCES, table(9)).step("a"))
        self.assertIsNone(F.Gaps(REFERENCES, table(9, lambda i, n, v: v + i / 100 if n == "a" else v)).step("a"))
        gaps = F.Gaps(REFERENCES, table(9, offset))
        for column in ("alone", "missing"):
            self.assertIsNone(gaps.step(column))
            self.assertIsNone(gaps.size_at(column, 151))

    def test_a_scale_fault_is_not_an_offset(self):
        gaps = F.Gaps(REFERENCES, table(9, offset))
        with mock.patch.object(F, "_follows", return_value=0.5):
            self.assertIsNone(gaps.step("a"))
        self.assertEqual(F._follows([1.0, 1.0], [0.0, 0.0]), 0.0, "a level that does not move says nothing")
        self.assertAlmostEqual(F._follows([1.5, 3.0, 4.5, None], [0.5, 1.0, 1.5, None]), 0.5)

    def test_the_size_at_a_record_needs_enough_records(self):
        gaps = F.Gaps(REFERENCES, table(9, offset))
        self.assertAlmostEqual(gaps.size_at("a", 151), SIZE, delta=0.05)
        self.assertAlmostEqual(gaps.size_at("a", 1), SIZE / 2, delta=0.1)
        self.assertIsNone(gaps.size_at("a", 5))


class RefineTest(unittest.TestCase):
    def refine(self, corrections, record, payload, odd, manual=(), references=REFERENCES):
        return F.refine({"corrections": corrections, "manual": list(manual)}, record, references, payload, twins(odd))

    def test_the_singled_out_sensor_gets_the_twins_size(self):
        gradual = {"column": "a", "mechanism": "calibration_offset", "reason": "gradual_change"}
        other = {"column": "b", "mechanism": "noise_increase", "reason": "not_correctable"}
        for given, manual in (([proposal(value=3.5)], [other]), ([], [gradual, other])):
            out = self.refine(given, hypotheses("a"), table(9, offset), "a", manual)
            (item,) = out["corrections"]
            self.assertEqual((item["column"], item["basis"], item["operation"]), ("a", "twin", "subtract"))
            self.assertAlmostEqual(item["value"], SIZE, delta=0.05)
            self.assertEqual(out["manual"], [other])

    def test_a_sensor_without_an_explanation_of_its_own_is_left_alone(self):
        out = self.refine([], hypotheses("b"), table(9, offset), "a")
        self.assertEqual(out, {"corrections": [], "manual": []})

    def test_two_estimates_that_differ_go_to_a_person(self):
        out = self.refine([proposal(value=3.5)], hypotheses("a"), table(9, offset), None)
        self.assertEqual(out, {"corrections": [], "manual": [{"column": "a", "mechanism": "calibration_offset", "reason": "estimates_differ"}]})
        out = self.refine([proposal(value=2.2)], hypotheses("a"), table(9, offset), None)
        self.assertEqual(out["corrections"], [{**proposal(value=2.2), "basis": "level"}])

    def test_what_the_twin_cannot_judge_stays(self):
        unit, lone = proposal("b", 10.0, 1, "divide"), proposal("alone", 1.0)
        out = self.refine([unit, lone], hypotheses("alone"), table(9), None)
        self.assertEqual(out["corrections"], [{**unit, "basis": "level"}, {**lone, "basis": "level"}])
        out = self.refine([unit], hypotheses("b", mechanism="unit_change"), table(9), "b")
        self.assertEqual(out["corrections"], [{**unit, "basis": "level"}])
        for references, given in (((), twins("a")), (REFERENCES, None)):
            out = F.refine({"corrections": [proposal()], "manual": []}, hypotheses("a"), references, table(9), given)
            self.assertEqual(out["corrections"], [{**proposal(), "basis": "level"}])


class TeamRun(unittest.TestCase):
    def test_the_proposal_is_judged_tried_and_waits_for_a_person(self):
        record, said, (sensor,), start = team(E.FIRST, "offset")
        verdicts = {v["verdict"] for v in record["judge"]["verdicts"] if v["agent"] in ("A30", "A31", "A32")}
        self.assertEqual(verdicts, {"accepted"})
        (fix,) = said["a30.correction"]
        self.assertEqual((fix["column"], fix["basis"], fix["executed"]), (sensor, "twin", False))
        self.assertLessEqual(abs(fix["from_record"] - start), 3)
        self.assertFalse(said["a31.sandbox"][0]["original_changed"])


class Demo(unittest.TestCase):
    def test_the_demo_files_are_the_generated_ones_and_get_the_planted_size(self):
        spec = importlib.util.spec_from_file_location("build_demo_file", Path(__file__).parents[1] / "tools/build_demo_file.py")
        tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tool)
        *references, new = tool.build_fix()
        self.assertEqual([p.read_bytes() for p in tool.FIX_TARGETS], [*references, new])
        step = F.Gaps(references, new).step("temp_c")
        self.assertEqual(step["from_record"], 106)
        self.assertAlmostEqual(step["value"], 6.46, delta=0.05)


class Measurement(unittest.TestCase):
    def test_a_proposal_is_scored_against_the_planted_size(self):
        self.assertEqual(E.score([], "offset", {"a": 2.0}), ({"none"}, []))
        self.assertEqual(E.score([proposal(value=2.2)], "offset", {"a": 2.0})[0], {"right"})
        self.assertEqual(E.score([proposal(value=3.0), proposal("b")], "offset", {"a": 2.0})[0], {"off", "healthy"})
        self.assertEqual(E.score([proposal()], "stuck", {"a": 2.0}), ({"off"}, []))
        self.assertEqual(E.score([proposal(value=10.0, operation="divide")], "unit", {"a": 2.0}), ({"right"}, []))
        self.assertEqual(E.score([proposal()], "unit", {"a": 2.0}), ({"off"}, []))

    def test_the_command_line(self):
        with mock.patch.object(E, "VARIANTS", ("clean", "offset")), mock.patch.object(E, "ProcessPoolExecutor", ThreadPoolExecutor):
            for extra in ([], ["--json", "--jobs", "2"]):
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    E.main(["--groups", "1", *extra])
                if extra:
                    self.assertEqual(json.loads(out.getvalue())["offset"]["twin"]["files"], 1)
                else:
                    self.assertIn("| clean | – | – |", out.getvalue())

    def test_the_report_quotes_the_measured_table(self):
        report = (Path(__file__).parents[1] / "docs/evaluation/correction-size.md").read_text(encoding="utf-8")
        measured = {"offset": ("1/100 (0–5%)", "52/100 (42–62%)"), "offset_spike": ("3/100 (1–8%)", "53/100 (43–62%)"),
                    "unit": ("70/100 (60–78%)", "70/100 (60–78%)")}
        for variant, cells in measured.items():
            self.assertIn("| %s | %s |" % (variant, " | ".join(cells)), report)


if __name__ == "__main__":
    unittest.main()
