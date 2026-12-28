# SPDX-License-Identifier: Apache-2.0
"""The files tools/page_windows.py hands to the page: generated groups and a small folder laid out like SKAB."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path[:0] = [str(Path(__file__).parents[1] / "tools"), str(Path(__file__).parent)]
import page_windows as W  # noqa: E402
from test_real_data_skab import recording  # noqa: E402


class WindowTests(unittest.TestCase):
    def test_generated_groups(self):
        items = list(W.generated(3000100, 1))
        self.assertEqual(len(items), 28)
        self.assertEqual({(i["set"], i["kind"]) for i in items if not i["sensors"]},
                         {("separate", "healthy"), ("coupled", "healthy"), ("coupled", "process")})
        self.assertTrue(all(len(i["refs"]) == 3 and i["file"].count("\n") == 401 for i in items))

    def test_machines_with_an_operating_mode(self):
        items = list(W.modes(3000100, 1))
        self.assertEqual([i["kind"] for i in items], ["healthy", "process", "offset_0.5", "offset_1", "part_offset_1", "labels"])
        self.assertEqual([i["sensors"] for i in items], [[], [], ["temp_c"], ["temp_c"], ["temp_c"], []])
        self.assertTrue(all(len(i["refs"]) == 5 and i["file"].startswith("ts,temp_c,flow_lpm,state\n") for i in items))

    def test_a_skab_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            for day in range(1, 7):
                path = Path(folder, "other", "%d.csv" % day)
                path.parent.mkdir(exist_ok=True)
                path.write_bytes(recording(day, start=300 if day == 6 else 570))
            path = Path(folder, "anomaly-free", "anomaly-free.csv")
            path.parent.mkdir()
            path.write_bytes(recording(9, start=None, records=2900))
            kinds = [(i["set"], i["case"], i["kind"]) for i in W.labelled(folder)]
            self.assertEqual(len(kinds), 5 * 2 * 2)
            self.assertNotIn("other/6", {k[1] for k in kinds})
            quiet = list(W.quiet(folder))
            self.assertEqual([i["case"] for i in quiet], [5, 6])
            self.assertEqual(quiet[1]["refs"][-1], quiet[0]["file"])
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(W.main(["quiet", folder]), 0)
            self.assertEqual(json.loads(out.getvalue()), quiet)

    def test_usage(self):
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual((W.main([]), W.main(["skab"])), (2, 2))
        self.assertIn("usage", err.getvalue())


if __name__ == "__main__":
    unittest.main()
