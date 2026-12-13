# SPDX-License-Identifier: Apache-2.0
"""The pure-noise trial behind the limit on long healthy files (tools/pure_noise_trial.py)."""
import importlib.util
from pathlib import Path
import random
import unittest
from unittest import mock

_SPEC = importlib.util.spec_from_file_location(
    "pure_noise_trial", Path(__file__).resolve().parents[1] / "tools" / "pure_noise_trial.py")
tool = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(tool)


class PureNoiseTrialTests(unittest.TestCase):
    def test_files_are_one_seeded_column(self):
        first = tool.noise_file(50, 3)
        self.assertEqual(first, tool.noise_file(50, 3))
        self.assertNotEqual(first, tool.noise_file(50, 4))
        lines = first.decode().splitlines()
        self.assertEqual((lines[0], len(lines), lines[1][:20], lines[2][:20]),
                         ("ts,value", 51, "2026-01-01T00:00:00,", "2026-01-01T00:01:00,"))

    def test_the_documented_short_case_has_no_finding(self):
        # thesis-summary.md: 0 / 40 files with a finding at 1,000 rows.
        self.assertEqual(tool.main(["1000"]), "1000 rows: 0/40 files with a finding (spike 0, level shift 0)")

    def test_the_documented_long_case_with_the_length_bound(self):
        # thesis-summary.md: 2 / 40 files at 20,000 rows once the threshold grows with the length (6 / 40 before).
        self.assertEqual(tool.main(["20000"]), "20000 rows: 2/40 files with a finding (spike 2, level shift 0)")

    def test_spikes_and_level_shifts_are_counted_apart(self):
        rnd = random.Random(1)
        base = [rnd.gauss(0, 1) for _ in range(200)]
        spike = base[:100] + [base[100] + 40] + base[101:]         # one isolated spike
        step = base[:100] + [v + 20 for v in base[100:]]           # one lasting step
        files = iter([("ts,value\n" + "\n".join("2026-01-01T%02d:%02d:00,%.4f" % (i // 60, i % 60, v)
                                                 for i, v in enumerate(series)) + "\n").encode() for series in (spike, step)])
        with mock.patch.object(tool, "noise_file", lambda rows, seed: next(files)):
            self.assertEqual(tool.count(200, files=2),
                             {"rows": 200, "files": 2, "spike": 1, "level_shift": 1, "either": 2})

    def test_default_lengths(self):
        self.assertEqual(tool.LENGTHS, (1000, 20000, 90000, 100000))
        with mock.patch.object(tool, "count", lambda rows: {"rows": rows, "files": 40, "spike": 1, "level_shift": 0,
                                                            "either": 1}):
            self.assertEqual(len(tool.main().splitlines()), 4)


if __name__ == "__main__":
    unittest.main()
