# SPDX-License-Identifier: Apache-2.0
import contextlib
import io
import json
from concurrent.futures import ThreadPoolExecutor
import unittest

from aegisflow_dr import small_gaps_eval as ev
from aegisflow_dr.profiling import read_table


class FilesTests(unittest.TestCase):
    def test_what_is_planted(self):
        for variant, empties in (("run_10", 10), ("scattered_20", 20), ("clean", 0), ("gappy", 12), ("gappy_more", 20)):
            refs, new, sensor = ev.files(3000000, variant)
            header, rows = read_table(new)
            marks = [row[header.index(sensor)] == "" for row in rows]
            self.assertEqual((len(refs), sum(marks)), (3, empties), variant)
            if variant == "run_10":
                self.assertTrue(all(marks[marks.index(True):marks.index(True) + 10]))
            header, rows = read_table(refs[0])
            self.assertEqual(sum(row[header.index(sensor)] == "" for row in rows), 12 if variant.startswith("gappy") else 0)

    def test_late_stamps(self):
        clean, late = ev.files(3000000, "clean")[1], ev.files(3000000, "late_5")[1]
        changed = [(a, b) for a, b in zip(read_table(clean)[1], read_table(late)[1]) if a != b]
        self.assertEqual(len(changed), 5)
        self.assertTrue(all(b[0].endswith(":30") and a[1:] == b[1:] for a, b in changed))


class EvaluateTests(unittest.TestCase):
    def test_small_faults_are_found_and_healthy_files_stay_quiet(self):
        report = ev.evaluate(groups=2)
        for variant, r in report["variants"].items():
            self.assertEqual(r["elsewhere"], 0, variant)
            self.assertEqual(r["now"], 0 if variant in ev.HEALTHY else 2, variant)
        self.assertEqual(report["variants"]["run_40"]["before"], 0)
        self.assertEqual(report["variants"]["run_80"]["before"], 2)
        self.assertEqual(ev.evaluate(groups=2, jobs=2, pool=ThreadPoolExecutor), report)

    def test_command_line(self):
        for args, check in ((["--groups", "1"], lambda t: "| run_10 | 0/1 | 1/1" in t),
                            (["--groups", "1", "--json"], lambda t: json.loads(t)["groups"] == 1)):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(ev.main(args), 0)
            self.assertTrue(check(out.getvalue()), args)


if __name__ == "__main__":
    unittest.main()
