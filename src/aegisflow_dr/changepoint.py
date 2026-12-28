# SPDX-License-Identifier: Apache-2.0
"""Change-onset estimation for monitored series: seasonal adjustment and a single mean/variance change point.

Deterministic and dependency-free. Thresholds are fixed in the design (docs/superpowers/specs/
2026-11-28-incident-investigation-design.md) from development data only:

* A series is *seasonal* when a single harmonic explains at least ``SEASONAL_R2`` of its variance. The period is
  searched on a 1 s grid from ``MIN_PERIOD`` to ``MAX_PERIOD`` and refined to ``PERIOD_STEP``.
* The change point is the maximum-likelihood split of a Gaussian series into two segments, each with its own mean,
  variance and (for a seasonal series) its own harmonic. Its statistic is twice the log-likelihood ratio against one
  segment; an estimate is *clear* at or above ``CLEAR_STATISTIC``. On clean development data (seeds 1-10, 90 windows
  of 400 s per sensor) the largest value was 17 for the non-seasonal sensors and 26 for the seasonal one.

An estimate says *when* the series changed, never *why*. Sums of floats use ``math.fsum`` (exactly rounded): the
built-in ``sum`` changed its float algorithm in Python 3.12, and results must not depend on the Python version.

Long files. Both searches first rank their candidates with a cheaper formula of the same quantity and then evaluate
with the exact one every candidate that rounding could make the best (``SCREEN``), so the answer is the one a full
search gives.
"""
import math
from array import array
from functools import lru_cache
from itertools import accumulate
from operator import mul

MIN_PERIOD, MAX_PERIOD, PERIOD_STEP, REFINE_SPAN = 20, 200, 0.05, 1.0
SEASONAL_R2 = 0.5
MIN_SEGMENT = 10
CLEAR_STATISTIC = 30.0
# Readings carry three decimals; the variance of a rounding error of 0.001 is the floor of any segment variance.
VARIANCE_FLOOR = 0.001 ** 2 / 12
# Bound on the rounding difference between the two formulas of a residual, as a share of the sum of squares: thousands
# of times the float precision. Candidates closer than this to the best one are compared exactly, and so is every
# candidate whose sine and cosine are (almost) constant or proportional at the measured times (below ``SOUND``), where
# the bound does not hold.
SCREEN = 1e-12
SOUND = 0.01


def _exact_product(xs, ys):
    return math.fsum(map(mul, xs, ys))


# For ranking candidates only: several times faster where Python has it (3.12); the answer is computed with ``fsum``.
_quick_product = getattr(math, "sumprod", _exact_product)


def _solve3(m, v):
    """Solve the 3x3 system ``m x = v`` by Gaussian elimination with partial pivoting; None when singular."""
    a = [row[:] + [rhs] for row, rhs in zip(m, v)]
    for col in range(3):
        pivot = max(range(col, 3), key=lambda r: abs(a[r][col]))
        if abs(a[pivot][col]) < 1e-12:
            return None
        a[col], a[pivot] = a[pivot], a[col]
        for row in range(col + 1, 3):
            factor = a[row][col] / a[col][col]
            a[row] = [x - factor * y for x, y in zip(a[row], a[col])]
    solution = [0.0, 0.0, 0.0]
    for row in (2, 1, 0):
        solution[row] = (a[row][3] - math.fsum(a[row][k] * solution[k] for k in range(row + 1, 3))) / a[row][row]
    return solution


def _centred(count, s, c, ss, sc, cc):
    """``(ss, sc, cc, determinant, sound)`` of the sine and cosine sums less their means; not sound when one of the two
    hardly varies or both vary together."""
    ss, sc, cc = ss - s * s / count, sc - s * c / count, cc - c * c / count
    determinant = ss * cc - sc * sc
    return ss, sc, cc, determinant, min(ss, cc) > SOUND * count and determinant > SOUND * ss * cc


def _basis(ts, period):
    """``(sines, cosines, gram, sound)`` of one harmonic of ``period`` at the times ``ts``; the values do not matter."""
    w = 2 * math.pi / period
    sines, cosines = array("d", [math.sin(w * t) for t in ts]), array("d", [math.cos(w * t) for t in ts])
    n, s, c, sc = float(len(sines)), math.fsum(sines), math.fsum(cosines), _exact_product(sines, cosines)
    ss, cc = _exact_product(sines, sines), _exact_product(cosines, cosines)
    return sines, cosines, [[n, s, c], [s, ss, sc], [c, sc, cc]], _centred(n, s, c, ss, sc, cc)[4]


@lru_cache(maxsize=8)
def _whole_periods(ts):
    """``[(period, basis)]`` of the coarse search. The sensors of a file, and files with the same sampling, share their
    times, so this is computed once for all of them (at most 6 MB each for 2,000 times)."""
    longest = min(MAX_PERIOD, (ts[-1] - ts[0]) / 3)
    return [(period, _basis(ts, period)) for period in range(MIN_PERIOD, int(longest) + 1)]


@lru_cache(maxsize=16)
def _near_periods(ts, coarse):
    """The same for the fine search around ``coarse``: the sensors of one process often share their cycle."""
    steps = int(round(REFINE_SPAN / PERIOD_STEP))
    periods = [round(coarse + k * PERIOD_STEP, 6) for k in range(-steps, steps + 1)]
    return [(period, _basis(ts, period)) for period in periods]


def _coefficients(basis, xs, total, product=_exact_product):
    """``(moment, coefficients or None)`` of the fit; ``total`` is the sum of ``xs``."""
    sines, cosines, gram, _ = basis
    moment = [total, product(sines, xs), product(cosines, xs)]
    return moment, _solve3(gram, moment)


def _exact_sse(basis, xs, coefficients):
    a, b, c = coefficients
    return math.fsum((x - a - b * s - c * k) ** 2 for s, k, x in zip(basis[0], basis[1], xs))


def harmonic_fit(ts, xs, period):
    """Least squares of ``x = a + b sin(wt) + c cos(wt)`` with ``w = 2 pi / period``; returns (a, b, c, sse) or None."""
    basis = _basis(ts, period)
    coefficients = _coefficients(basis, xs, math.fsum(xs))[1]
    return None if coefficients is None else (*coefficients, _exact_sse(basis, xs, coefficients))


def _best_period(bases, xs, total, square):
    """``(period, sse)`` of the harmonic that fits best, the first one on a tie; ``square`` is the sum of squares."""
    fits = []
    for period, basis in bases:
        moment, coefficients = _coefficients(basis, xs, total, _quick_product)
        rough = None if coefficients is None or not basis[3] else square - math.fsum(map(mul, coefficients, moment))
        fits.append((rough, period, basis))
    limit = min((rough for rough, *_ in fits if rough is not None), default=0.0) + 2 * SCREEN * square
    close = [(period, basis, _coefficients(basis, xs, total)[1]) for rough, period, basis in fits
             if rough is None or rough <= limit]
    return min(((period, math.inf if coefficients is None else _exact_sse(basis, xs, coefficients))
                for period, basis, coefficients in close), key=lambda item: item[1])


def seasonal_period(ts, xs):
    """``{"period": seconds or None, "r2": share explained}`` of the best single harmonic of the series.

    ``period`` is None (not seasonal) when the series is too short for three cycles of ``MIN_PERIOD``, is constant, or
    the best harmonic explains less than ``SEASONAL_R2`` of the variance.
    """
    if len(xs) != len(ts) or len(xs) < 3 * MIN_PERIOD:
        return {"period": None, "r2": None}
    mean = math.fsum(xs) / len(xs)
    total = math.fsum((x - mean) ** 2 for x in xs)
    if total == 0:
        return {"period": None, "r2": None}
    ts = tuple(ts)
    bases = _whole_periods(ts)
    if not bases:
        return {"period": None, "r2": None}
    summed, square = math.fsum(xs), math.fsum(map(mul, xs, xs))
    coarse = _best_period(bases, xs, summed, square)[0]
    best, sse = _best_period(_near_periods(ts, coarse), xs, summed, square)
    r2 = 1 - sse / total
    return {"period": best if r2 >= SEASONAL_R2 else None, "r2": round(r2, 6)}


def _log_variance(sse, count):
    return count * math.log(max(sse / count, VARIANCE_FLOOR))


def _split_level(xs, min_segment):
    """``(cost of one segment, first best split, its cost)`` when a segment has a mean and a variance."""
    n = len(xs)
    sums, squares = list(accumulate(xs, initial=0.0)), list(accumulate(map(mul, xs, xs), initial=0.0))
    total, square, best, index = sums[n], squares[n], math.inf, None
    for k in range(min_segment, n - min_segment + 1):
        left, right, rest = sums[k], total - sums[k], n - k
        cost = _log_variance(squares[k] - left * left / k, k) \
            + _log_variance(square - squares[k] - right * right / rest, rest)
        if cost < best:
            index, best = k, cost
    return _log_variance(square - total * total / n, n), index, best


def _split_wave(xs, times, period, min_segment):
    """The same when a segment also has its own harmonic of ``period``; a cost is None when a fit is singular."""
    n, w = len(xs), 2 * math.pi / period
    sines, cosines = [math.sin(w * t) for t in times], [math.cos(w * t) for t in times]
    prefix = [list(accumulate(values, initial=0.0)) for values in (
        sines, cosines, map(mul, sines, sines), map(mul, sines, cosines), map(mul, cosines, cosines),
        xs, map(mul, sines, xs), map(mul, cosines, xs), map(mul, xs, xs))]

    def parts(a, b):
        return [p[b] - p[a] for p in prefix]

    def exact(a, b):
        s, c, ss, sc, cc, m, ms, mc, square = parts(a, b)
        moment = [m, ms, mc]
        solution = _solve3([[float(b - a), s, c], [s, ss, sc], [c, sc, cc]], moment)
        return None if solution is None else _log_variance(square - math.fsum(map(mul, solution, moment)), b - a)

    def rough(a, b):
        """``(lowest, highest)`` the exact cost can be; no bound for a segment shorter than one cycle or otherwise not
        ``SOUND``, or for one the wave explains almost fully."""
        s, c, ss, sc, cc, m, ms, mc, square = parts(a, b)
        count = b - a
        ss, sc, cc, determinant, sound = _centred(count, s, c, ss, sc, cc)
        if not sound or times[b - 1] - times[a] < period:
            return -math.inf, math.inf
        ms, mc = ms - s * m / count, mc - c * m / count
        sse = square - m * m / count - (cc * ms * ms - 2 * sc * ms * mc + ss * mc * mc) / determinant
        slack = SCREEN * square
        if sse <= 1000 * slack or sse <= 2 * count * VARIANCE_FLOOR:
            return -math.inf, math.inf
        cost, width = _log_variance(sse, count), 2 * count * slack / sse
        return cost - width, cost + width

    splits = range(min_segment, n - min_segment + 1)
    bounds = [(left[0] + right[0], left[1] + right[1]) for left, right in ((rough(0, k), rough(k, n)) for k in splits)]
    limit, best, index = min(high for _, high in bounds), math.inf, None
    for k, (low, _) in zip(splits, bounds):
        if low <= limit:
            left, right = exact(0, k), exact(k, n)
            if left is not None and right is not None and left + right < best:
                index, best = k, left + right
    return exact(0, n), index, best


def change_point(xs, *, times=None, period=None, min_segment=MIN_SEGMENT):
    """``{"index", "statistic", "clear"}`` of the best two-segment split, or None below two minimum segments.

    Each segment has its own mean and variance and, when ``period`` is given (with ``times``), its own harmonic of
    that period, so a seasonal sensor that freezes, shifts, scales or gets noisier is modelled without assuming the
    wave continues unchanged. ``index`` is the first value of the second segment. Ties go to the earliest split, and
    splits whose fit is singular are skipped.
    """
    n = len(xs)
    if period is not None and (times is None or len(times) != n):
        raise ValueError("A seasonal change point needs one time per value")
    if n < 2 * min_segment:
        return None
    whole, index, best = _split_level(xs, min_segment) if period is None else _split_wave(xs, times, period, min_segment)
    if whole is None or index is None:
        return None
    statistic = round(max(0.0, whole - best), 6)
    return {"index": index, "statistic": statistic, "clear": statistic >= CLEAR_STATISTIC}
