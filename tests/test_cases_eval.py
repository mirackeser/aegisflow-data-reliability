# SPDX-License-Identifier: Apache-2.0
"""The measurement of earlier judged analyses (``aegisflow_dr.cases_eval``)."""
import contextlib
import io
import json
import unittest

from aegisflow_dr import cases_eval as E


class PartsTests(unittest.TestCase):
    def test_verdicts_and_rename(self):
        self.assertEqual(E.verdict_of("clean"), "false_alarm")
        self.assertEqual(E.verdict_of("unit_change"), "confirmed")
        self.assertEqual(E._rename(b"ts,temp_c,pressure_kpa,flow_lpm\n1,2,3,4\n"), b"ts,TT101,PT101,FT101\n1,2,3,4\n")
        renamed = E.signature_of(940, "unit_change", renamed=True)
        self.assertIn("check:distribution_shift@PT101", renamed)

    def test_library_and_flip(self):
        plain, flipped = E.library(groups=1), E.library(groups=1, flip=1.0)
        self.assertEqual(len(plain), len(E.SCENARIOS))
        self.assertEqual({i["id"]: i["verdict"] for i in plain}["900:clean"], "false_alarm")
        self.assertTrue(all(a["verdict"] != b["verdict"] for a, b in zip(plain, flipped)))
        self.assertEqual([i["signature"] for i in plain], [i["signature"] for i in flipped])

    def test_score(self):
        self.assertEqual(E.score("unit_change", {"signature": [], "matches": []}), (None, None, 0, 0, None, 0))
        self.assertEqual(E.score("unit_change", {"signature": ["x"], "matches": []}), (False, None, 0, 0, None, 0))
        shown = [{"file": "unit_change", "verdict": "confirmed"}, {"file": "other", "verdict": "false_alarm"}]
        found = {"signature": ["x"], "matches": shown, "tally": {"confirmed": 1, "false_alarm": 1, "checking": 0}}
        # A tie between verdicts counts as "confirmed".
        self.assertEqual(E.score("unit_change", found), (True, True, 1, 2, True, 1))
        self.assertEqual(E.score("clean", found), (True, False, 0, 2, False, 1))


class RunTests(unittest.TestCase):
    def test_run_summary_and_markdown(self):
        summary = E.summarise(E.run(groups=1))
        self.assertEqual(summary["clean"]["empty_signature"], 1)
        self.assertEqual(summary["unit_change"]["top_same"]["hits"], 1)
        self.assertEqual(summary["all"]["queries"], len(E.SCENARIOS))
        text = E.markdown(summary, groups=1)
        self.assertIn("| clean | 1/1 | n/a | n/a | n/a | n/a | n/a | none |", text)
        renamed = E.summarise(E.run(groups=1, renamed=True))
        self.assertEqual(renamed["unit_change"]["answered"]["hits"], 0)
        self.assertEqual(renamed["sampling_config_change"]["answered"]["hits"], 1)
        self.assertIn("query columns renamed", E.markdown(renamed, groups=1, renamed=True))

    def test_top_from_another_scenario_is_counted(self):
        rows = [{"scenario": "a", "answered": True, "top_same": False, "top": "b", "same": 0, "shown": 1, "agrees": True,
                 "right": 1}]
        item = E.summarise(rows)["all"]
        self.assertEqual(item["top_other"], {"b": 1})
        self.assertIn("| all | 0/1 |", E.markdown({"all": item}))
        self.assertIn("b 1 |", E.markdown({"all": item}))

    def test_main(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(E.main(["--groups", "1", "--json"]), 0)
        self.assertEqual(set(json.loads(out.getvalue())), {"plain", "wrong_verdicts", "renamed"})
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            E.main(["--groups", "1"])
        self.assertEqual(out.getvalue().count("Library groups 900-900"), 3)


if __name__ == "__main__":
    unittest.main()
