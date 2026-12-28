# SPDX-License-Identifier: Apache-2.0
import math
from random import Random
import unittest
from unittest import mock

from aegisflow_dr import changepoint as cp


def wave(n, period=100.0, amplitude=3.0, noise=0.5, seed=1, mean=20.0):
    rng = Random(seed)
    ts = list(range(n))
    return ts, [mean + amplitude * math.sin(2 * math.pi * t / period) + rng.gauss(0, noise) for t in ts]


def full_harmonic(ts, xs, period):
    """The least-squares harmonic written out sum by sum, for comparison."""
    w = 2 * math.pi / period
    basis = [(1.0, math.sin(w * t), math.cos(w * t)) for t in ts]
    gram = [[math.fsum(f[i] * f[j] for f in basis) for j in range(3)] for i in range(3)]
    fit = cp._solve3(gram, [math.fsum(f[i] * x for f, x in zip(basis, xs)) for i in range(3)])
    return None if fit is None else (*fit, math.fsum((x - fit[0] - fit[1] * f[1] - fit[2] * f[2]) ** 2
                                                     for f, x in zip(basis, xs)))


def full_period(ts, xs):
    """``seasonal_period`` that fits every candidate period exactly, without ranking them first."""
    mean = math.fsum(xs) / len(xs)
    total = math.fsum((x - mean) ** 2 for x in xs)

    def sse(period):
        fit = full_harmonic(ts, xs, period)
        return math.inf if fit is None else fit[3]

    coarse = min(range(cp.MIN_PERIOD, int(min(cp.MAX_PERIOD, (ts[-1] - ts[0]) / 3)) + 1), key=sse)
    best = min((round(coarse + k * cp.PERIOD_STEP, 6) for k in range(-20, 21)), key=sse)
    r2 = 1 - sse(best) / total
    return {"period": best if r2 >= cp.SEASONAL_R2 else None, "r2": round(r2, 6)}


def full_split(xs, times=None, period=None):
    """``change_point`` that fits both segments of every split exactly, without ranking the splits first."""
    w = 2 * math.pi / period if period else 0.0
    features = [(1.0,) if period is None else (1.0, math.sin(w * t), math.cos(w * t)) for t in times or range(len(xs))]
    p, n = len(features[0]), len(xs)
    grams, moments, squares = [[[0.0] * p for _ in range(p)]], [[0.0] * p], [0.0]
    for f, x in zip(features, xs):
        grams.append([[grams[-1][i][j] + f[i] * f[j] for j in range(p)] for i in range(p)])
        moments.append([moments[-1][i] + f[i] * x for i in range(p)])
        squares.append(squares[-1] + x * x)

    def cost(a, b):
        gram = [[grams[b][i][j] - grams[a][i][j] for j in range(p)] for i in range(p)]
        moment, square = [moments[b][i] - moments[a][i] for i in range(p)], squares[b] - squares[a]
        if p == 1:
            sse = square - moment[0] * moment[0] / gram[0][0]
        else:
            fit = cp._solve3(gram, moment)
            if fit is None:
                return None
            sse = square - math.fsum(c * m for c, m in zip(fit, moment))
        return (b - a) * math.log(max(sse / (b - a), cp.VARIANCE_FLOOR))

    whole, best = cost(0, n), None
    for k in range(cp.MIN_SEGMENT, n - cp.MIN_SEGMENT + 1):
        left, right = cost(0, k), cost(k, n)
        if left is not None and right is not None and (best is None or left + right < best[1]):
            best = (k, left + right)
    if whole is None or best is None:
        return None
    statistic = round(max(0.0, whole - best[1]), 6)
    return {"index": best[0], "statistic": statistic, "clear": statistic >= cp.CLEAR_STATISTIC}


def series(seed, n):
    """``(times, values)`` of one of several shapes: noise, waves, steps, stuck, rounded and far from zero."""
    rng = Random(seed)
    ts = [t + (0.3 if seed % 5 == 1 and t % 7 == 0 else 0.0) for t in range(n)]
    ts = [t * (20.0 if seed % 5 == 2 else 1.0) for t in ts]
    xs = [rng.gauss(0, 1) + (seed % 3) * math.sin(2 * math.pi * t / 37.5) for t in ts]
    if seed % 4 == 1:
        xs = [x + (4 if i >= n // 3 else 0) for i, x in enumerate(xs)]
    if seed % 4 == 2:
        xs = [x if i < n // 2 else xs[n // 2] for i, x in enumerate(xs)]
    if seed % 4 == 3:
        xs = [round(x) + 100000.0 for x in xs]
    return ts, xs


class FullSearchTests(unittest.TestCase):
    """Ranking the candidates first must not change any answer: the results are equal to the last digit."""

    def test_the_period_is_the_one_a_full_search_finds(self):
        for seed in range(20):
            with self.subTest(seed=seed):
                ts, xs = series(seed, 70 + 13 * (seed % 6))
                self.assertEqual(cp.seasonal_period(ts, xs), full_period(ts, xs))
                self.assertEqual(cp.harmonic_fit(ts, xs, 33), full_harmonic(ts, xs, 33))

    def test_the_split_is_the_one_a_full_search_finds(self):
        for seed in range(20):
            for period in (None, 24, 20, 57.3, 190):
                with self.subTest(seed=seed, period=period):
                    ts, xs = series(seed, 20 + 17 * (seed % 9))
                    self.assertEqual(cp.change_point(xs, times=ts, period=period), full_split(xs, ts, period))

    def test_only_a_few_splits_of_a_long_series_are_fitted_exactly(self):
        ts, xs = wave(3000, seed=8)
        xs = [x + (2 if t >= 1700 else 0) for t, x in zip(ts, xs)]
        with mock.patch.object(cp, "_solve3", wraps=cp._solve3) as solve:
            found = cp.change_point(xs, times=ts, period=100)
        self.assertLessEqual(abs(found["index"] - 1700), 3)
        self.assertLess(solve.call_count, 1000)  # a full search needs two fits for each of the 2,981 splits

    def test_the_whole_periods_of_the_same_times_are_computed_once(self):
        ts, xs = wave(300, seed=9)
        cp._whole_periods.cache_clear()
        for _ in range(3):
            cp.seasonal_period(ts, xs)
        self.assertEqual(cp._whole_periods.cache_info()[:2], (2, 1))


class HarmonicTests(unittest.TestCase):
    def test_fit_recovers_a_clean_harmonic(self):
        ts = list(range(300))
        xs = [5 + 2 * math.sin(2 * math.pi * t / 50) - math.cos(2 * math.pi * t / 50) for t in ts]
        a, b, c, sse = cp.harmonic_fit(ts, xs, 50)
        self.assertAlmostEqual(a, 5, places=6)
        self.assertAlmostEqual(b, 2, places=6)
        self.assertAlmostEqual(c, -1, places=6)
        self.assertLess(sse, 1e-9)

    def test_fit_is_none_when_the_basis_is_singular(self):
        self.assertIsNone(cp.harmonic_fit([3] * 10, list(range(10)), 40))
        self.assertIsNone(cp.harmonic_fit([20 * k for k in range(10)], list(range(10)), 20))  # sin(wt) is always 0

    def test_seasonal_period_of_a_wave_and_of_noise(self):
        ts, xs = wave(600)
        found = cp.seasonal_period(ts, xs)
        self.assertAlmostEqual(found["period"], 100, delta=0.5)
        self.assertGreater(found["r2"], 0.9)
        rng = Random(2)
        flat = cp.seasonal_period(ts, [rng.gauss(0, 1) for _ in ts])
        self.assertIsNone(flat["period"])
        self.assertLess(flat["r2"], cp.SEASONAL_R2)

    def test_seasonal_period_refuses_short_constant_or_spanless_series(self):
        self.assertEqual(cp.seasonal_period(list(range(59)), [float(t % 7) for t in range(59)]), {"period": None, "r2": None})
        self.assertEqual(cp.seasonal_period(list(range(80)), [1.0] * 80), {"period": None, "r2": None})
        self.assertEqual(cp.seasonal_period([0] * 80, [float(k % 5) for k in range(80)]), {"period": None, "r2": None})
        self.assertEqual(cp.seasonal_period([1, 2], [1.0] * 3), {"period": None, "r2": None})

    def test_seasonal_period_skips_singular_periods(self):
        ts = [20 * k for k in range(60)]
        xs = [math.sin(2 * math.pi * t / 120) for t in ts]
        self.assertAlmostEqual(cp.seasonal_period(ts, xs)["period"], 120, delta=0.1)


class ChangePointTests(unittest.TestCase):
    def test_mean_shift_is_located(self):
        rng = Random(3)
        xs = [rng.gauss(0, 1) for _ in range(200)] + [rng.gauss(3, 1) for _ in range(150)]
        found = cp.change_point(xs)
        self.assertLessEqual(abs(found["index"] - 200), 3)
        self.assertTrue(found["clear"])
        self.assertGreater(found["statistic"], cp.CLEAR_STATISTIC)

    def test_variance_change_and_a_flat_segment(self):
        rng = Random(4)
        noisy = [rng.gauss(0, 1) for _ in range(200)] + [rng.gauss(0, 3) for _ in range(200)]
        self.assertLessEqual(abs(cp.change_point(noisy)["index"] - 200), 10)
        stuck = [rng.gauss(0, 1) for _ in range(100)] + [0.25] * 60
        self.assertEqual(cp.change_point(stuck)["index"], 100)

    def test_no_change_is_not_clear(self):
        rng = Random(5)
        found = cp.change_point([rng.gauss(0, 1) for _ in range(400)])
        self.assertFalse(found["clear"])
        self.assertGreaterEqual(found["statistic"], 0)

    def test_seasonal_series_with_per_segment_harmonics(self):
        ts, xs = wave(400, seed=6)
        stuck = xs[:250] + [xs[249]] * 150
        found = cp.change_point(stuck, times=ts, period=100)
        self.assertLessEqual(abs(found["index"] - 250), 1)
        self.assertTrue(found["clear"])
        shifted = xs[:200] + [x + 3.3 for x in xs[200:]]
        self.assertLessEqual(abs(cp.change_point(shifted, times=ts, period=100)["index"] - 200), 3)
        self.assertFalse(cp.change_point(xs, times=ts, period=100)["clear"])

    def test_a_seasonal_split_needs_matching_times(self):
        with self.assertRaises(ValueError):
            cp.change_point([1.0] * 30, period=100)
        with self.assertRaises(ValueError):
            cp.change_point([1.0] * 30, times=list(range(29)), period=100)

    def test_singular_fits_are_skipped(self):
        ts = [20 * k for k in range(30)]  # sin(2 pi t / 20) is always 0: every harmonic fit is singular
        self.assertIsNone(cp.change_point([float(k % 3) for k in range(30)], times=ts, period=20))
        ts = [0] * 12 + list(range(12, 40))  # the first segments are singular, later ones are not
        found = cp.change_point([0.0] * 20 + [5.0] * 20, times=ts, period=50)
        self.assertGreaterEqual(found["index"], 12)

    def test_constant_series_ties_to_the_earliest_split_and_short_series(self):
        self.assertEqual(cp.change_point([1.0] * 30), {"index": cp.MIN_SEGMENT, "statistic": 0.0, "clear": False})
        self.assertIsNone(cp.change_point([1.0] * (2 * cp.MIN_SEGMENT - 1)))
        self.assertEqual(cp.change_point([0.0] * 4 + [9.0] * 4, min_segment=2)["index"], 4)
