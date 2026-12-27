# SPDX-License-Identifier: Apache-2.0
"""The measurement of the reference update proposal (``aegisflow_dr.adaptive_eval``)."""
import contextlib
import io
import json
import unittest

from aegisflow_dr import adaptive_eval as E


def column(rows, i):
    return [float(r[i]) for r in rows]


class PartsTests(unittest.TestCase):
    def test_batches_change_only_temp_from_batch_three(self):
        none, sd = E.batches(1000, "none")
        step, _ = E.batches(1000, "step")
        drift, _ = E.batches(1000, "drift")
        self.assertEqual(len(none), E.BATCHES)
        for k in range(E.START):
            self.assertEqual(step[k], none[k])
        moved = lambda rows, k: round((sum(column(rows[k], 1)) - sum(column(none[k], 1))) / 400 / sd["temp_c"], 2)
        self.assertEqual([moved(step, k) for k in (3, 9)], [E.STEP_SD, E.STEP_SD])
        self.assertEqual([moved(drift, k) for k in (3, 4, 9)], [0.5, 1.0, 3.5])
        self.assertEqual(column(step[5], 2), column(none[5], 2))
        self.assertEqual(E.batches(1000, "step"), E.batches(1000, "step"), "reproducible")

    def test_faults(self):
        rows, sd = E.batches(1000, "none")
        batch = rows[4]
        unit = E.fault(batch, "unit", sd)
        self.assertEqual(column(unit, 2)[:200], column(batch, 2)[:200])
        self.assertAlmostEqual(column(unit, 2)[300], 10 * column(batch, 2)[300], places=2)
        offset = E.fault(batch, "offset", sd)
        self.assertAlmostEqual(column(offset, 3)[0] - column(batch, 3)[0], E.FAULT_SD * sd["flow_lpm"], places=2)
        stuck = E.fault(batch, "stuck", sd)
        self.assertEqual(len(set(r[1] for r in stuck[200:])), 1)
        self.assertEqual(column(stuck, 1)[:200], column(batch, 1)[:200])


class RunTests(unittest.TestCase):
    def test_a_blocked_proposal_keeps_the_reference(self):
        from unittest import mock
        with mock.patch.object(E.adaptive, "propose", return_value={"status": "blocked", "reasons": ["probe_missed"]}):
            rows, _ = E.run_group(1000, "step")
        held = [r for r in rows if r["way"] != "fixed"]
        self.assertTrue(all(r["alarm"] and not r["saved"] for r in held), "every file is still reported, nothing saved")

    def test_run_summary_markdown_and_main(self):
        rows, wrong = E.run(groups=1)
        self.assertEqual(len(rows), 3 * 3 * 7)
        self.assertEqual(len(wrong), 3 * 7 * 3)
        summary = E.summarise(rows, wrong)
        self.assertEqual(summary["ways"]["none/fixed"]["alarms"]["hits"], 0)
        self.assertEqual(summary["ways"]["step/fixed"]["alarms"]["hits"], 7)
        self.assertLess(summary["ways"]["step/restart"]["alarms"]["hits"], 7)
        self.assertEqual(summary["ways"]["step/fixed"]["saved"], 0)
        self.assertEqual(summary["wrong"]["unit"]["blocked"]["hits"], 21)
        text = E.markdown(summary, groups=1)
        self.assertIn("| none/fixed | 0/7 (0.0%", text)
        self.assertIn("| stuck | 21/21", text)
        empty = E.summarise([], [])
        self.assertIn("| none/fixed | n/a |", E.markdown(empty))
        self.assertIn("| unit | n/a | none |", E.markdown(empty))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(E.main(["--groups", "1", "--json"]), 0)
        self.assertEqual(set(json.loads(out.getvalue())), {"ways", "wrong"})
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            E.main(["--groups", "1"])
        self.assertIn("Groups 1000-1000", out.getvalue())


if __name__ == "__main__":
    unittest.main()
