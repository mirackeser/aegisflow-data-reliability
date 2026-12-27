# SPDX-License-Identifier: Apache-2.0
import contextlib
import io
import json
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

from aegisflow_dr import profiles_eval as E


class ProfilesEvalTest(unittest.TestCase):
    def test_files_hold_what_the_variant_says(self):
        for world, variants in E.WORLDS.items():
            refs = [E.make(world, 9000, i) for i in range(E.REFERENCES[world])]
            for variant in variants:
                columns, start = E.current(world, 9000, variant, refs)
                self.assertEqual(columns, E.current(world, 9000, variant, refs)[0])
                self.assertEqual("state" in columns, world == "mode")
                self.assertEqual(start is None, "offset" not in variant)
                clean = E.make(world, 9000, E.REFERENCES[world] + 2, variant.startswith("part"))
                self.assertEqual(columns["flow_lpm"], clean["flow_lpm"])
                self.assertEqual(columns["temp_c"] == clean["temp_c"], start is None)
                if start:
                    self.assertEqual(columns["temp_c"][:start - 1], clean["temp_c"][:start - 1])
        self.assertEqual(len(E.make("daily", 1, 0, part=True)["ts"]), 48)
        self.assertEqual(E.make("weekly", 1, 0, part=True)["ts"][0], "2026-03-07T00:00:00")  # a Saturday
        self.assertNotEqual(E.make("mode", 1, 0, wrong_labels=True)["state"], E.make("mode", 1, 0)["state"])

    def test_run_summary_and_main(self):
        cases = E.run(1, first=9000)
        self.assertEqual(len(cases), sum(len(v) for v in E.WORLDS.values()))
        by = {(c["world"], c["variant"]): c for c in cases}
        self.assertEqual(by["mode", "offset_1"]["profile"], ["temp_c"])
        self.assertEqual(by["flat", "clean"]["contexts"], {"temp_c": [], "flow_lpm": []})
        summary = E.summarise(cases)
        self.assertEqual(summary["files"]["mode", "part"]["profile"]["n"], 1)
        self.assertIsNone(summary["contexts"]["flat"]["right"])
        self.assertIn("| daily | offset_1 | temp_c |", E.markdown(summary, 1, 9000))
        with mock.patch.object(E, "one", lambda group: cases), mock.patch.object(E, "ProcessPoolExecutor", ThreadPoolExecutor):
            for args, check in ((["--groups", "2", "--jobs", "2"], lambda s: self.assertIn("Groups 1600-1601", s)),
                                (["--groups", "1", "--json"], lambda s: self.assertIn("daily/clean", json.loads(s)["files"]))):
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    self.assertEqual(E.main(args), 0)
                check(out.getvalue())


if __name__ == "__main__":
    unittest.main()
