# SPDX-License-Identifier: Apache-2.0
"""The SKAB tool on a small generated folder of the same layout. The real data is never committed."""
import contextlib
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
import importlib.util
import io
import json
from pathlib import Path
from random import Random
import tempfile
import unittest

spec = importlib.util.spec_from_file_location("real_data_skab", Path(__file__).parents[1] / "tools/real_data_skab.py")
K = importlib.util.module_from_spec(spec)
spec.loader.exec_module(K)


def recording(day, start=570, records=800, move=8.0):
    """A SKAB file: semicolons, a time stamp with a space, two sensors and the two label columns."""
    rng, lines = Random(day), ["datetime;Flow;Pressure;anomaly;changepoint"]
    for i in range(records):
        bad = start is not None and i >= start
        stamp = datetime(2020, 3, 1 + day, 10) + timedelta(seconds=i)
        lines.append("%s;%.4f;%.4f;%.1f;%.1f" % (stamp.isoformat(" "), 32 + rng.gauss(0, 0.5) - (move if bad else 0),
                                                 1 + rng.gauss(0, 0.2), bad, i == start))
    return ("\n".join(lines) + "\n").encode()


class WindowTests(unittest.TestCase):
    def test_labels_are_read_and_never_given_to_a_method(self):
        header, rows, start = K.load(recording(1))
        self.assertEqual((header, len(rows[0]), start), (["datetime", "Flow", "Pressure"], 3, 570))
        self.assertIsNone(K.load(recording(1, start=None))[2])

    def test_the_run_as_its_own_reference(self):
        rows = list(range(1000))
        blocks, healthy, fault, begin = K.same(rows, 570)
        self.assertEqual([(b[0], b[-1]) for b in blocks], [(0, 199), (200, 399)])
        self.assertEqual((healthy[0], healthy[-1], fault[0], fault[-1], fault[begin]), (400, 569, 520, 719, 570))
        self.assertEqual(K.same(rows, 700)[1][0], 500, "at most 200 records")
        self.assertIsNone(K.same(rows, 549)[1], "fewer than 150 records")
        self.assertIsNotNone(K.same(rows, 550)[1])

    def test_other_runs_as_the_reference(self):
        runs = [([(k, i) for i in range(900)], 500 + k) for k in range(8)]
        blocks, healthy, fault, begin = K.other(runs, 0)
        self.assertEqual([b[0][0] for b in blocks], [1, 2, 3, 4, 5], "the nearest in time, never the run itself")
        self.assertEqual([len(b) for b in blocks], [501, 502, 503, 504, 505], "their healthy beginnings only")
        self.assertEqual((len(healthy), len(fault), fault[begin]), (500, 500, (0, 500)))
        self.assertEqual(sorted(b[0][0] for b in K.other(runs, 4)[0]), [1, 2, 3, 5, 6])


class RunTests(unittest.TestCase):
    def test_a_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            for day in range(1, 7):
                path = Path(folder, "valve1" if day < 4 else "other", "%d.csv" % day)
                path.parent.mkdir(exist_ok=True)
                path.write_bytes(recording(day, start=300 if day == 6 else 500 if day == 5 else 570))
            Path(folder, "anomaly-free").mkdir()
            Path(folder, "anomaly-free", "anomaly-free.csv").write_bytes(b"not read")
            result = K.run(folder, jobs=2, pool=ThreadPoolExecutor)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(K.main([folder]), 0)
            self.assertEqual(json.loads(out.getvalue()), json.loads(json.dumps(result)))
        self.assertEqual(result["left_out"], ["other/6"])
        own, others = result["plans"]["same"], result["plans"]["other"]
        self.assertEqual((own["runs"], own["no_healthy_window"], others["no_healthy_window"]), (5, ["other/5"], []))
        for plan, healthy in ((own, 4), (others, 5)):
            for method in ("range", "three_sigma", "full", "beyond"):
                self.assertEqual((plan["methods"][method]["fault"]["hits"], plan["methods"][method]["fault"]["n"]), (5, 5), method)
                self.assertEqual(plan["methods"][method]["healthy"]["n"], healthy)
        self.assertEqual((own["start"]["located"], own["start"]["near"]), (5, 5))
        self.assertIn(("Flow", 5), own["named"]["fault"])

    def test_nothing_located(self):
        said = {m: [] for m in K.METHODS}
        summary = K.summarise([{"run": "a", "plan": "same", "fault": said, "off": None, "healthy": None}])
        self.assertEqual(summary["start"], {"located": 0, "near": 0, "median": None})
        self.assertEqual(summary["methods"]["full"]["healthy"], {"hits": 0, "n": 0, "low": None, "high": None})


if __name__ == "__main__":
    unittest.main()
