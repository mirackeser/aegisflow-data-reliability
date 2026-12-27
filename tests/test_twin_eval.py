# SPDX-License-Identifier: Apache-2.0
import contextlib
import io
import json
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

from aegisflow_dr import twin_eval as E


class TwinEvalTest(unittest.TestCase):
    def test_only_the_named_sensor_changes_and_only_from_the_named_record(self):
        for variant in E.VARIANTS:
            columns, sensor, start = E.values(1380, variant)
            self.assertEqual({len(v) for v in columns.values()}, {E.RECORDS})
            self.assertEqual(columns, E.values(1380, variant)[0])
            self.assertEqual(sensor is not None, variant in E.FAULTY)
            if variant == "alone":
                self.assertEqual(sensor, "humidity")
            if sensor:
                self.assertTrue(101 <= start <= 251)
        self.assertNotEqual(E.values(1380, "reference", 0)[0], E.values(1380, "reference", 1)[0])

    def test_run_summary_markdown_and_main(self):
        cases, answers = E.run(1)
        self.assertEqual([c["variant"] for c in cases], list(E.VARIANTS))
        self.assertEqual({a["kind"] for a in answers}, {"common", "valve"})
        summary = E.summarise(cases, answers)
        self.assertEqual(summary["variants"]["offset_2"]["isolated"]["hits"], 1)
        self.assertEqual(summary["variants"]["clean"]["departs"]["hits"], 0)
        self.assertIsNone(summary["variants"]["alone"]["delay"])
        self.assertIn("| stuck |", E.markdown(summary, 1))
        # the same machine again: main only has to pass its options on, with threads in place of the processes
        for args, check in ((["--groups", "1", "--jobs", "2"], lambda s: self.assertEqual(s, E.markdown(summary, 1) + "\n")),
                            (["--groups", "1", "--json"], lambda s: self.assertEqual(json.loads(s), json.loads(json.dumps(summary))))):
            out = io.StringIO()
            with contextlib.redirect_stdout(out), mock.patch.object(E, "one", lambda group: (cases, answers)), \
                    mock.patch.object(E, "ProcessPoolExecutor", ThreadPoolExecutor):
                self.assertEqual(E.main(args), 0)
            check(out.getvalue())


if __name__ == "__main__":
    unittest.main()
