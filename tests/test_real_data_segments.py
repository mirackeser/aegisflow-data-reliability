# SPDX-License-Identifier: Apache-2.0
"""tools/real_data_segments.py on generated windows; the real file is never in the repository."""
from pathlib import Path
from random import Random
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import real_data_segments as T  # noqa: E402


def window(seed, day):
    """Two weeks of hours: one common load drives every column."""
    rng, rows = Random(seed), []
    for i in range(T.WINDOW):
        load = rng.gauss(0, 1)
        rows.append(["2026-01-%02dT%02d:00:00" % (day + i // 24, i % 24)]
                    + ["%.3f" % (50 + j + load + rng.gauss(0, 0.1)) for j in range(len(T.NAMES))])
    return rows


class RealDataSegmentsTests(unittest.TestCase):
    def test_load_blanks_the_missing_code_and_reads_decimal_commas(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "a.csv")
            path.write_text("Date;Time;x\n10/03/2004;18.00.00;2,6;-200;" + ";".join(["1"] * 11) + ";;\n;;;\n")
            rows = T.load(path)
        self.assertEqual(rows, [["2004-03-10T18:00:00", "2.6", ""] + ["1"] * 11])

    def test_a_planted_offset_is_located_and_the_twin_does_not_vouch_for_it(self):
        unmodified, planted, proposals, refined = T.pair(1, window(1, 1), window(2, 15))
        self.assertEqual({x["column"] for x in unmodified}, set(T.NAMES))
        self.assertEqual((proposals, refined), ([], []))
        self.assertEqual([x["column"] for x in planted], T.NAMES)
        for item in planted:
            self.assertEqual(item["evidence"], "strong")
            self.assertLessEqual(abs(item["located"] - item["start"]), 2)
            self.assertFalse(item["agrees"])
            twin = item["column"] in T.NAMES[:8]  # the twin looks at eight sensors
            self.assertEqual((item["refined"]["basis"], item["others"]), ("twin" if twin else "level", 0))
            self.assertLess(abs(item["refined"]["value"] / item["planted"] - 1), 0.05 if twin else 0.25)
        self.assertTrue(any(item["automatic"] for item in planted))


if __name__ == "__main__":
    unittest.main()
