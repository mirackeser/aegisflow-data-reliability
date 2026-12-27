# SPDX-License-Identifier: Apache-2.0
"""Where a sensor's distance from its reference is heading, from the analyses already made.

Input: one sensor's distances from the reference mean in earlier analyses against the same reference, oldest first, in
reference standard deviations (``shift`` in a saved analysis). ``project`` fits a straight line to the last ``WINDOW``
of them and says, only when the distances really follow a trend, which range the next analysis should fall in and
within how many analyses the line reaches a tolerance limit that the person picks.

It is not a remaining-useful-life estimate and gives no days: nothing here knows the sensor's physical life, and the
step is one analysis, whatever time lies between two. It says "if the trend goes on like this".

When nothing is projected (``state``):

- ``few``: fewer than ``MIN_POINTS`` distances;
- ``none``: an exact two-sided Mann-Kendall test does not reject "no trend" at ``ALPHA``, or the line moves towards the
  reference, not away from it;
- ``jump``: one step between two analyses makes up more than ``JUMP_SHARE`` of the whole change: a level that moved
  once, not a trend.

Otherwise ``past`` (the last distance is already at the limit), ``reaches`` (the line reaches the limit within
``HORIZON`` analyses; ``earliest`` and ``latest`` are where the edges of the prediction interval reach it, ``latest`` is
None when that is beyond the horizon) or ``beyond`` (a trend, but not at the limit within ``HORIZON`` analyses).

The interval is the ordinary least-squares prediction interval at ``LEVEL`` (Student's t), with the residual sd never
taken below ``FLOOR_SD``: a few points on an almost perfect line must not give an interval of no width. ``checked`` says
how the same rule did on this sensor so far: for every earlier point where it gave a forecast, whether the next
distance fell in the interval. Every constant was fixed before the measurement (``forecast_eval``).
"""
import math

from .pipeline import InputRejected

VERSION = "forecast-v1"
MIN_POINTS, WINDOW, MAX_POINTS = 5, 8, 100
ALPHA, LEVEL, HORIZON = 0.05, 0.9, 5
JUMP_SHARE, FLOOR_SD = 0.5, 0.05
DEFAULT_LIMIT, MIN_LIMIT, MAX_LIMIT = 2.0, 0.5, 10.0
MAX_SERIES, MAX_SHIFT = 40, 1e6
STATEMENT = ("If the trend goes on like this: a straight line through the last analyses, not a failure date. "
             "It counts analyses, not days, and does not estimate the sensor's remaining life.")
# Student's t, 0.95 quantile, by degrees of freedom (points - 2).
T95 = {3: 2.353, 4: 2.132, 5: 2.015, 6: 1.943}


def kendall_p(values):
    """Exact two-sided p-value of the Mann-Kendall test: under "no trend" every order of n values is equally likely."""
    n = len(values)
    score = sum((b > a) - (b < a) for i, a in enumerate(values) for b in values[i + 1:])
    # counts[d]: the orders of n values with d pairs out of order (the score is then pairs - 2d)
    counts = [1]
    for size in range(2, n + 1):
        grown = [0] * (len(counts) + size - 1)
        for d, c in enumerate(counts):
            for extra in range(size):
                grown[d + extra] += c
        counts = grown
    pairs = n * (n - 1) // 2
    return sum(c for d, c in enumerate(counts) if abs(pairs - 2 * d) >= abs(score)) / math.factorial(n)


def _line(values):
    """The least-squares line and a function giving [low, point, high] ``step`` analyses after the last one."""
    n = len(values)
    mid, mean = (n - 1) / 2, math.fsum(values) / n
    sxx = math.fsum((i - mid) ** 2 for i in range(n))
    slope = math.fsum((i - mid) * (v - mean) for i, v in enumerate(values)) / sxx
    residual = math.fsum((v - mean - slope * (i - mid)) ** 2 for i, v in enumerate(values))
    sd = max(FLOOR_SD, math.sqrt(residual / (n - 2)))

    def at(step):
        x = n - 1 + step - mid
        half = T95[n - 2] * sd * math.sqrt(1 + 1 / n + x * x / sxx)
        return [mean + slope * x - half, mean + slope * x, mean + slope * x + half]

    return slope, at


def _fit(values):
    """(state, slope, at) for the last ``WINDOW`` values; ``state`` is None when there is a trend to project."""
    values = values[-WINDOW:]
    if len(values) < MIN_POINTS:
        return "few", None, None
    slope, at = _line(values)
    if kendall_p(values) > ALPHA or slope * at(0)[1] <= 0:
        return "none", slope, at
    if max(abs(b - a) for a, b in zip(values, values[1:])) > JUMP_SHARE * abs(values[-1] - values[0]):
        return "jump", slope, at
    return None, slope, at


def _first(at, sign, edge, limit):
    """The first step up to ``HORIZON`` where an edge of the interval (0 near the reference, 2 far) is at the limit."""
    for step in range(1, HORIZON + 1):
        low, point, high = sorted(sign * v for v in at(step))
        if (low, point, high)[edge] >= limit:
            return step
    return None


def _check(values, limit):
    if type(values) is not list or len(values) > MAX_POINTS:
        raise InputRejected("A series must be a list of at most %d numbers" % MAX_POINTS)
    if any(type(v) not in (int, float) or not math.isfinite(v) or abs(v) > MAX_SHIFT for v in values):
        raise InputRejected("A series holds only finite numbers")
    if type(limit) not in (int, float) or not MIN_LIMIT <= limit <= MAX_LIMIT:
        raise InputRejected("The limit must be between %g and %g" % (MIN_LIMIT, MAX_LIMIT))


def project(values, limit=DEFAULT_LIMIT):
    """The projection of one sensor's distances, oldest first. See the module text for the states."""
    _check(values, limit)
    hits = made = 0
    for k in range(MIN_POINTS, len(values)):
        state, _, at = _fit(values[:k])
        if state is None:
            low, _, high = at(1)
            made += 1
            hits += low <= values[k] <= high
    state, slope, at = _fit(values)
    out = {"state": state, "points": len(values), "used": min(len(values), WINDOW), "limit": limit, "slope": None,
           "next": None, "steps": None, "earliest": None, "latest": None, "path": [],
           "checked": {"made": made, "inside": hits}}
    if state is not None:
        return out
    sign = 1 if slope > 0 else -1
    out["slope"] = round(slope, 4)
    out["path"] = [[round(v, 4) for v in at(step)] for step in range(1, HORIZON + 1)]
    out["next"] = out["path"][0]
    if sign * values[-1] >= limit:
        out["state"] = "past"
        return out
    out["steps"] = _first(at, sign, 1, limit)
    out["state"] = "beyond" if out["steps"] is None else "reaches"
    if out["steps"] is not None:
        out["earliest"], out["latest"] = _first(at, sign, 2, limit), _first(at, sign, 0, limit)
    return out


def project_all(series, limit=DEFAULT_LIMIT):
    """``project`` for every sensor of ``series`` ({name: distances})."""
    if type(series) is not dict or len(series) > MAX_SERIES:
        raise InputRejected("series must be an object of at most %d sensors" % MAX_SERIES)
    return {"version": VERSION, "statement": STATEMENT, "limit": limit, "horizon": HORIZON, "min_points": MIN_POINTS,
            "level": LEVEL, "sensors": {name: project(values, limit) for name, values in series.items()}}
