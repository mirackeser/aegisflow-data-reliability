# SPDX-License-Identifier: Apache-2.0
"""The reference update proposal (``aegisflow_dr.adaptive``)."""
import unittest
from unittest import mock

from aegisflow_dr import adaptive, adaptive_eval as ae, baseline_eval as be, hypotheses_eval as he
from aegisflow_dr.pipeline import InputRejected
from aegisflow_dr.profiling import read_table


def small(name_values, start=0):
    names = list(name_values)
    lines = ["ts," + ",".join(names)]
    for i in range(200):
        lines.append("2026-01-01T%02d:%02d:00,%s" % ((start + i) // 60, (start + i) % 60,
                                                  ",".join(str(name_values[n](i)) for n in names)))
    return ("\n".join(lines) + "\n").encode()


class ProbeTests(unittest.TestCase):
    def test_faults_written_into_one_column(self):
        header = ["ts", "a", "b"]
        rows = [["t1", "1", "5"], ["t2", "", "5"], ["t3", "nan", "5"], ["t4", "2", "5"]]
        unit = read_table(adaptive.probe(header, rows, "a", "unit_late", 1.0))[1]
        self.assertEqual([r[1] for r in unit], ["1", "", "nan", "20.0"])
        offset = read_table(adaptive.probe(header, rows, "a", "offset", 2.0))[1]
        self.assertEqual([r[1] for r in offset], ["4.0", "", "nan", "5.0"])
        self.assertEqual([r[2] for r in offset], ["5"] * 4)


class ProposeTests(unittest.TestCase):
    def test_a_clean_file_can_be_added(self):
        references, current, as_of, _ = he.scenario(940, "clean")
        p = adaptive.propose(list(references), current, as_of=as_of)
        self.assertEqual((p["version"], p["mode"], p["status"], p["reasons"]), (adaptive.VERSION, "add", "ready", []))
        self.assertEqual((p["references"], p["dropped"], p["findings_now"], p["in_file"]), (4, 0, [], []))
        self.assertEqual(len(p["probes"]), 6)
        self.assertTrue(all(x["caught"] for x in p["probes"]))
        self.assertTrue(all(abs(m["shift_sd"]) < 0.1 for m in p["moves"]))
        self.assertEqual((p["offset_sd"], p["max_move_sd"], p["statement"]), (1.5, 1.0, adaptive.STATEMENT))
        full = adaptive.propose(list(references) + list(references)[:2], current)
        self.assertEqual((full["references"], full["dropped"]), (5, 1))

    def test_a_new_operating_point(self):
        rows, sd = ae.batches(1000, "step")
        files = [be._csv(b) for b in rows]
        self.assertEqual(adaptive.propose(files[:3], files[5])["status"], "ready")  # 1.5 s moves the set by about 0.4 s
        far = [list(r) for r in rows[5]]
        for row in far:
            row[1] = "%.3f" % (float(row[1]) + 4.5 * sd["temp_c"])  # 6 s from the first set in all
        moved = be._csv(far)
        add = adaptive.propose(files[:3], moved)
        self.assertEqual((add["status"], add["reasons"]), ("blocked", ["large_move"]))
        self.assertEqual(add["findings_now"][0], {"check": "distribution_shift", "column": "temp_c"})
        restart = adaptive.propose(files[:3], moved, mode="restart")
        self.assertEqual((restart["status"], restart["references"], restart["dropped"]), ("ready", 1, 3))
        self.assertGreater(restart["moves"][0]["shift_sd"], 1.0)

    def test_a_broken_file_is_not_proposed(self):
        references, current, as_of, _ = he.scenario(940, "stuck_sensor")
        p = adaptive.propose(list(references), current, as_of=as_of)
        self.assertEqual((p["status"], p["reasons"]), ("blocked", ["in_file_problems"]))
        self.assertEqual(p["in_file"], [{"check": "flatline", "column": "temp_c", "count": 250}])

    def test_a_missed_test_fault_blocks(self):
        references, current, as_of, _ = he.scenario(940, "clean")
        real = adaptive.compare
        calls = []

        def compare(record, payload, as_of=None):
            calls.append(1)
            found = real(record, payload, as_of=as_of)
            return {**found, "findings": []} if len(calls) == 1 else found
        with mock.patch.object(adaptive, "compare", compare):
            p = adaptive.propose(list(references), current, as_of=as_of)
        self.assertEqual((p["status"], p["reasons"]), ("blocked", ["probe_missed"]))

    def test_constant_and_new_columns(self):
        old = small({"x": lambda i: i % 7, "k": lambda i: 3})
        new = small({"x": lambda i: i % 7, "k": lambda i: 3, "z": lambda i: i % 5}, start=200)
        p = adaptive.propose([old], new, mode="restart")
        moves = {m["column"]: m for m in p["moves"]}
        self.assertIsNone(moves["k"]["shift_sd"])  # no spread in the reference
        self.assertEqual((moves["z"]["old_mean"], moves["z"]["shift_sd"]), (None, None))
        self.assertEqual({x["column"] for x in p["probes"]}, {"x", "z"})

    def test_rejected_inputs(self):
        references, current, _, _ = he.scenario(940, "clean")
        for args, kwargs in (((list(references), current.decode()), {}), ((tuple(references), current), {}),
                             ((list(references), current), {"mode": "replace"})):
            with self.assertRaises(InputRejected):
                adaptive.propose(*args, **kwargs)


if __name__ == "__main__":
    unittest.main()
