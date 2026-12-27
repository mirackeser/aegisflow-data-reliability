# SPDX-License-Identifier: Apache-2.0
import itertools
import unittest

from aegisflow_dr import forecast as F
from aegisflow_dr.pipeline import InputRejected


class ForecastTest(unittest.TestCase):
    def test_kendall_p_is_the_exact_permutation_share(self):
        def score(v):
            return sum((b > a) - (b < a) for a, b in itertools.combinations(v, 2))
        orders = [score(v) for v in itertools.permutations(range(5))]
        for values in ([1, 2, 3, 4, 5], [1, 2, 3, 5, 4], [5, 1, 4, 2, 3], [5, 4, 3, 2, 1]):
            want = sum(abs(o) >= abs(score(values)) for o in orders) / len(orders)
            self.assertAlmostEqual(F.kendall_p(values), want)
        self.assertEqual(F.kendall_p([1.0] * 6), 1.0)

    def test_a_steady_drift_reaches_the_limit_within_a_range(self):
        got = F.project([0.1, 0.4, 0.7, 1.0, 1.25])
        self.assertEqual((got["state"], got["steps"], got["earliest"], got["latest"]), ("reaches", 3, 2, 4))
        self.assertEqual(got["next"][1], 1.56)
        self.assertLess(got["next"][0], 1.5)
        self.assertGreater(got["next"][2], 1.6)
        self.assertEqual((len(got["path"]), got["checked"]), (F.HORIZON, {"made": 0, "inside": 0}))
        # The next file (1.5) lies in that interval, and the projection says so about itself.
        self.assertEqual(F.project([0.1, 0.4, 0.7, 1.0, 1.25, 1.5])["checked"], {"made": 1, "inside": 1})
        self.assertEqual(F.project([0.1, 0.4, 0.7, 1.0, 1.25, 4.0])["checked"], {"made": 1, "inside": 0})

    def test_a_drift_below_the_reference_is_the_mirror_image(self):
        up, down = F.project([0.1, 0.4, 0.7, 1.0, 1.25]), F.project([-0.1, -0.4, -0.7, -1.0, -1.25])
        self.assertEqual([down[k] for k in ("state", "steps", "earliest", "latest")],
                         [up[k] for k in ("state", "steps", "earliest", "latest")])
        self.assertEqual(down["next"], [-v for v in reversed(up["next"])])

    def test_the_other_states(self):
        self.assertEqual(F.project([0.1, 0.4, 0.7, 1.0])["state"], "few")
        self.assertEqual(F.project([])["state"], "few")
        self.assertEqual(F.project([0.1, -0.1, 0.2, 0.0, 0.1])["state"], "none")
        self.assertEqual(F.project([2.0, 1.6, 1.2, 0.8, 0.4])["state"], "none", "coming back to the reference")
        self.assertEqual(F.project([0.0, 0.01, 0.02, 1.5, 1.51])["state"], "jump")
        self.assertEqual(F.project([1.0, 1.3, 1.6, 1.9, 2.2])["state"], "past")
        slow = F.project([0.1, 0.2, 0.3, 0.4, 0.5])
        self.assertEqual((slow["state"], slow["steps"], slow["earliest"]), ("beyond", None, None))
        self.assertIsNone(F.project([0.1, 0.4, 0.3, 0.7, 0.9, 1.0])["latest"], "the slow edge does not reach the limit")
        for state in ("few", "none", "jump"):
            values = {"few": [1], "none": [0] * 5, "jump": [0.0, 0.01, 0.02, 1.5, 1.51]}[state]
            self.assertIsNone(F.project(values)["next"])

    def test_only_the_last_window_is_fitted(self):
        tail = [0.1 * i for i in range(1, F.WINDOW + 1)]
        self.assertEqual(F.project([9, -9, 4] + tail)["path"], F.project(tail)["path"])
        self.assertEqual(F.project([9, -9, 4] + tail)["used"], F.WINDOW)

    def test_every_window_has_its_quantile(self):
        self.assertEqual(sorted(F.T95), list(range(F.MIN_POINTS - 2, F.WINDOW - 1)))

    def test_project_all_and_rejected_input(self):
        out = F.project_all({"a": [0.1, 0.4, 0.7, 1.0, 1.25], "b": []}, 1.5)
        self.assertEqual((out["limit"], out["sensors"]["a"]["steps"], out["sensors"]["b"]["state"]), (1.5, 1, "few"))
        self.assertIn("does not estimate", out["statement"])
        for series in (None, [], {"a": None}, {"a": [True]}, {"a": ["1"]}, {"a": [float("nan")]}, {"a": [1e7]},
                       {"a": [0.0] * (F.MAX_POINTS + 1)}, {str(i): [] for i in range(F.MAX_SERIES + 1)}):
            with self.assertRaises(InputRejected):
                F.project_all(series)
        for limit in (None, True, "2", 0, 11, float("nan")):
            with self.assertRaises(InputRejected):
                F.project_all({"a": []}, limit)


if __name__ == "__main__":
    unittest.main()
