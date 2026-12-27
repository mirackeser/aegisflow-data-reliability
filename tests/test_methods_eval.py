# SPDX-License-Identifier: Apache-2.0
import contextlib
import io
import json
import unittest
from concurrent.futures import ThreadPoolExecutor
from random import Random
from unittest import mock

from aegisflow_dr import methods_eval as M

SMALL = {"separate": ("clean", "stuck", "offset"), "coupled": ("clean", "process", "offset", "clock")}


class FilesTest(unittest.TestCase):
    def test_a_fault_changes_only_its_sensors_and_only_from_its_start(self):
        for world, variants in M.WORLDS.items():
            refs = M.references(world, 9000)
            clean = M.current(world, 9000, "clean", refs)[0]
            for variant in variants:
                columns, sensors, start = M.current(world, 9000, variant, refs)
                self.assertEqual({len(v) for v in columns.values()}, {M.RECORDS}, variant)
                self.assertEqual(columns, M.current(world, 9000, variant, refs)[0])
                if variant in ("clean", "process"):
                    self.assertEqual((sensors, start), ([], None))
                    continue
                self.assertEqual(len(sensors), 2 if variant == "two_offsets" else 1)
                self.assertEqual({n for n in clean if clean[n] != columns[n]}, set(sensors), variant)
                self.assertEqual(start is None, variant in M.NO_START)
                if start and variant != "offset_spike":
                    self.assertTrue(all(clean[s][:start - 1] == columns[s][:start - 1] for s in sensors), variant)

    def test_an_offset_is_only_an_offset(self):
        refs = M.references("separate", 9000)
        clean = M.current("separate", 9000, "clean", refs)[0]
        columns, (sensor,), start = M.current("separate", 9000, "offset", refs)
        steps = [b - a for a, b in zip(clean[sensor], columns[sensor])]
        self.assertEqual(set(steps[:start - 1]), {0.0})
        self.assertGreater(min(steps[start - 1:]), 0)
        self.assertAlmostEqual(min(steps[start - 1:]), max(steps[start - 1:]))

    def test_empty_values_are_empty_cells(self):
        self.assertEqual(M.csv_bytes({"a": [None] + [1.0] * (M.RECORDS - 1)}, 0).decode().splitlines()[1:3],
                         ["2026-01-01T00:00:00,", "2026-01-01T00:01:00,1.0000"])


class RecordMethodsTest(unittest.TestCase):
    def test_the_forest_and_the_local_outlier_factor_rank_a_far_point_first(self):
        rng = Random(1)
        points = [(rng.gauss(0, 1), rng.gauss(0, 1)) for _ in range(300)]
        for model in (M._Forest(points, 0), M._Lof(points)):
            self.assertGreater(model.score((8, 8)), max(model.score(p) for p in points[:50]))
        self.assertAlmostEqual(M._Lof(points).score((0, 0)), 1, delta=0.25)  # as dense as its neighbours
        self.assertEqual([M._Forest._path(n) for n in (0, 1, 2)], [0, 0, 1])
        self.assertAlmostEqual(M._Forest._path(256), 10.24, places=2)  # the value of the original paper
        self.assertEqual(M._Forest([(1.0,)] * 20, 0).score((1.0,)), M._Forest([(1.0,)] * 20, 0).score((5.0,)))

    def test_a_file_is_flagged_above_twice_the_usual_count(self):
        flat = {"a": [float(i % 10) for i in range(M.RECORDS)]}
        judge = M.Records("range", [dict(flat) for _ in range(3)])
        far = {"a": [99.0 if i in (5, 6, 7, 8) else v for i, v in enumerate(flat["a"])]}
        self.assertEqual(judge.judge(flat), {})
        self.assertEqual(judge.judge(far), {"a": 9})  # the fourth outlying record
        self.assertEqual(judge.judge({"a": [None] * 3 + far["a"][3:7] + flat["a"][7:]}), {})
        self.assertEqual(M.Records("three_sigma", [dict(flat) for _ in range(3)]).judge(far), {"a": 9})

    def test_mcnemar_is_the_exact_binomial_test(self):
        self.assertEqual([M.mcnemar(0, 0), M.mcnemar(3, 3), M.mcnemar(5, 0)], [1.0, 1.0, 0.0625])


class RunTest(unittest.TestCase):
    def test_a_finding_the_references_have_too_is_not_counted(self):
        refs = M.references("separate", 9000)
        payloads = [M.csv_bytes(r, i) for i, r in enumerate(refs)]
        base, now = M.build_baseline(payloads), M.csv_bytes(M.current("separate", 9000, "clean", refs)[0], 3)
        spikes = {"findings": [{"check": "outlier", "column": "temp_c", "records": [7]}]}
        with mock.patch.object(M, "compare", return_value={"findings": []}), mock.patch.object(M, "profile_csv", return_value=spikes):
            self.assertEqual(M.layers(payloads, base, set(), now)[0]["fixed"], {"temp_c": 7})
            self.assertEqual(M.layers(payloads, base, {("outlier", "temp_c")}, now)[0]["fixed"], {})

    def test_a_broken_relation_without_a_sensor_flags_the_file_until_the_twin_names_one(self):
        refs = M.references("coupled", 9000)
        payloads = [M.csv_bytes(r, i) for i, r in enumerate(refs)]
        base, now = M.build_baseline(payloads), M.csv_bytes(M.current("coupled", 9000, "clean", refs)[0], 3)
        broken = {"findings": [{"intervals": [{"first_record": 91}]}]}
        for odd in (None, "temp_c"):
            twins = {"isolated": odd, "sensors": [{"sensor": "temp_c", "status": "departs", "departures": [{"first_record": 121}]}]}
            with mock.patch.object(M.relations, "describe", return_value=broken), mock.patch.object(M.twin, "describe", return_value=twins), \
                    mock.patch.object(M.relations, "attribute", return_value=[{"status": "between"}]), \
                    mock.patch.object(M, "compare", return_value={"findings": []}), mock.patch.object(M, "profile_csv", return_value={"findings": []}), \
                    mock.patch.object(M.segments, "flagged", return_value=[]):
                said = M.layers(payloads, base, set(), now)[0]
            self.assertEqual((said["segments"], said["relations"]), ({}, {"": 91}))
            self.assertEqual(said["full"], {odd: 121} if odd else {"": 91})

    def test_run_summary_markdown_and_main(self):
        with mock.patch.object(M, "WORLDS", SMALL), mock.patch.object(M, "TREES", 10), mock.patch.object(M, "LOF_POINTS", 100):
            cases = M.run(1, first=9000)
            self.assertEqual([(c["world"], c["variant"]) for c in cases], [(w, v) for w, vs in SMALL.items() for v in vs])
            by = {(c["world"], c["variant"]): c for c in cases}
            self.assertEqual(set(by["separate", "stuck"]["said"]["full"]), set(by["separate", "stuck"]["sensors"]))
            self.assertTrue(by["coupled", "process"]["said"]["twin"])
            self.assertEqual(by["coupled", "process"]["said"]["full"], {})  # every sensor moved with the others
            self.assertTrue(by["coupled", "offset"]["found"]["full"])
            self.assertEqual(by["separate", "clean"]["cause"], None)
            summary = M.summarise(cases)
            self.assertEqual(summary["methods"]["full"]["recall"]["n"], 4)
            self.assertIsNone(summary["methods"]["lof"]["named"])
            self.assertEqual(set(summary["best"]), set(M.RECORD_METHODS))
            spent = M.cost(9000, ("clean",))
            self.assertEqual(set(spent), set(M.METHODS))
            text = M.markdown(summary, spent, 1, 9000)
            for part in ("| lof |", "| clock |", "Root cause: first", "| With the limit chosen"):
                self.assertIn(part, text)
            for args, check in ((["--groups", "1", "--jobs", "2"], lambda s: self.assertIn("Groups 1500-1500", s)),
                                (["--groups", "1", "--json"], lambda s: self.assertIn("against", json.loads(s)))):
                out = io.StringIO()
                with contextlib.redirect_stdout(out), mock.patch.object(M, "one", lambda group: cases), \
                        mock.patch.object(M, "cost", lambda: spent), mock.patch.object(M, "ProcessPoolExecutor", ThreadPoolExecutor):
                    self.assertEqual(M.main(args), 0)
                check(out.getvalue())


if __name__ == "__main__":
    unittest.main()
