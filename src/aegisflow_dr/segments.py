# SPDX-License-Identifier: Apache-2.0
"""Change points and slow drift inside the new file, per numeric sensor: diagnostic evidence beside the fixed rules.

The fixed rules (``baseline.compare`` and ``profiling``) decide what is a problem and what is a change to review. This
module does not change that. It says, for each numeric sensor of the new file:

* **where** its level or spread changed: the single best split of ``changepoint.change_point`` (a Gaussian mean and
  variance split, the one the plant simulation and the ``spread_ratio`` probe already use), with the mean, standard
  deviation and median of each side, the shift in reference standard deviations and the record (and time) of the split;
* **how** it changed: ``step`` when two flat segments fit the values better than one straight line, else ``gradual``;
  ``flat_sides`` says whether the level inside each side moves less than ``FLAT_SIDES`` of the step, by an upper bound
  (least-squares slope plus two standard errors, times the side's span): a drift fits a step better than a line, but
  its sides are not flat, and in noisy data the bound is wide, so fewer steps count as verified;
* ``quarter_means``: the mean of each quarter of the file without its cycle, so a shift of the whole file can be told
  from one that starts later or grows (A30 corrects the whole file only when every quarter agrees);
* **how fast** it drifted: the Theil-Sen slope (the median of pairwise slopes, robust to a few spikes) times the length
  of the file, in reference standard deviations.

False-alarm control. A healthy series also has a best split and a slope, so neither is evidence by itself:

* values beyond ``CLIP_MAD`` scaled median absolute deviations from a running median of ``CLIP_WINDOW`` values are
  clipped before the split, so a few spikes cannot make one (a step moves the running median and is kept);
* a split counts only at or above ``changepoint.CLEAR_STATISTIC``, and a drift only when it moves the level by at least
  ``DRIFT_MIN_SD`` reference standard deviations;
* both must also exceed ``REFERENCE_MARGIN`` times the largest value the same measurement gives on any of the healthy
  reference files (the *reference ceiling*): a process that moves this much in its healthy data is not flagged for
  moving this much again. Without reference files the evidence is ``unchecked``;
* a sensor needs at least ``MIN_VALUES`` numeric values.

Seasonality. When the healthy reference files of a sensor have a cycle (a single harmonic explains at least half of
their variance, ``changepoint.seasonal_period``, periods of 20 to 200 records), the split gives each segment its own
harmonic of that period, and the shape, slope and segment statistics are measured on the series less its harmonic.
The period comes from the references because a step in the new file can hide the cycle there; the new file's longer
segment is checked for the same period (``period_check``). The cycle is placed by record number (or elapsed time), so
a missing or inserted record does not shift its phase, and spikes are clipped after the cycle is removed. Longer
cycles (a daily cycle of minute data) are not modelled.

Evidence words: ``strong`` (all conditions hold), ``uncertain`` (the new file has a cycle of another period than
the references, or one they lack, so the model does not fit and a person should look), ``within_reference`` (above the fixed threshold but not above the
reference ceiling), ``insufficient`` (below the fixed threshold), ``unchecked`` (no reference files), ``step`` (for a
drift: the change is better described as a step, reported under ``change``). None of them is a fault determination: a
real change of the process looks the same. Thresholds are fixed here before any evaluation and recorded in the output.
"""
import math
from statistics import fmean, median, pstdev

from .changepoint import CLEAR_STATISTIC, MIN_SEGMENT, change_point, harmonic_fit, seasonal_period
from .pipeline import InputRejected
from .profiling import MAX_COLUMNS, kind_of, parse_timestamp, read_table

VERSION = "segments-v1"
CHANGE_METHOD, DRIFT_METHOD = "gaussian_mean_variance_split", "theil_sen_slope"
MIN_VALUES = 4 * MIN_SEGMENT
MAX_SLOPE_POINTS = 300
CLIP_MAD = 6.0
CLIP_WINDOW = 11
DRIFT_MIN_SD = 1.0
FLAT_SIDES = 0.5  # a verified step: within each side the level moves (upper bound) less than this share of the step
REFERENCE_MARGIN = 1.5
MAD_SCALE = 1.4826
PERIOD_VALUES = 2000  # the period is estimated on at most this many values of each reference file
PERIOD_TOLERANCE = 0.1  # the new file "matches" the references' cycle within 10 % of its period
UNCERTAIN_PERIODS = ("differs", "new_in_file")
STATEMENT = ("Where and how a sensor's level or spread changed inside the new file. Evidence beside the fixed rules, "
             "not a fault determination: a real change of the process looks the same.")


def _r(value, digits=6):
    return None if value is None else round(value, digits)


def _clip(values):
    """Values pulled back to ``CLIP_MAD`` scaled MADs around a running median of ``CLIP_WINDOW`` values: an isolated
    spike stands out from its neighbours and is clipped, while a step or a drift moves the running median with it and
    is kept. (A global median would clip the shorter side of a large step.)"""
    n, half = len(values), CLIP_WINDOW // 2
    # The middle of an odd window is its median; only the ends of the series have a shorter window.
    local = [sorted(values[i - half:i + half + 1])[half] if half <= i < n - half
             else median(values[max(0, i - half):i + half + 1]) for i in range(n)]
    spread = MAD_SCALE * median(abs(v - m) for v, m in zip(values, local))
    if spread == 0:
        return list(values)
    return [min(m + CLIP_MAD * spread, max(m - CLIP_MAD * spread, v)) for v, m in zip(values, local)]


def theil_sen(values, xs=None):
    """Median of pairwise slopes (per unit of ``xs``, default the position), on at most ``MAX_SLOPE_POINTS`` evenly
    spaced values."""
    n = len(values)
    xs = list(range(n)) if xs is None else xs
    if n < 2:
        return None
    step = max(1, math.ceil(n / MAX_SLOPE_POINTS))
    points = [(xs[i], values[i]) for i in range(0, n, step)]
    slopes = [(yb - ya) / (xb - xa) for k, (xa, ya) in enumerate(points) for xb, yb in points[k + 1:] if xb != xa]
    return median(slopes) if slopes else None


def _line_sse(xs, values):
    mx, my = fmean(xs), fmean(values)
    sxx = math.fsum((x - mx) ** 2 for x in xs)
    slope = math.fsum((x - mx) * (v - my) for x, v in zip(xs, values)) / sxx if sxx else 0.0
    return math.fsum((v - my - slope * (x - mx)) ** 2 for x, v in zip(xs, values))


def _side_change_bound(xs, values):
    """Upper bound of how far the level moves inside one side: |OLS slope| plus two standard errors, times the span."""
    n = len(values)
    if n < 3:
        return 0.0
    mx, my = fmean(xs), fmean(values)
    sxx = math.fsum((x - mx) ** 2 for x in xs)
    if not sxx:
        return 0.0
    slope = math.fsum((x - mx) * (v - my) for x, v in zip(xs, values)) / sxx
    sse = math.fsum((v - my - slope * (x - mx)) ** 2 for x, v in zip(xs, values))
    se = math.sqrt(sse / (n - 2) / sxx)
    return (abs(slope) + 2 * se) * (xs[-1] - xs[0])


def _step_sse(values, k):
    sides = [(part, fmean(part)) for part in (values[:k], values[k:])]
    return math.fsum(math.fsum((v - mean) ** 2 for v in part) for part, mean in sides)


def _wave(xs, values, period):
    """The whole-file harmonic of ``period`` at every ``xs`` (zeros without a period or a fit)."""
    fit = harmonic_fit(xs, values, period) if period else None
    if fit is None:
        return [0.0] * len(values)
    w = 2 * math.pi / period
    return [fit[1] * math.sin(w * x) + fit[2] * math.cos(w * x) for x in xs]


def _measure(xs, values, period=None):
    """Split, shape and drift of one series. With a period the cycle is removed before spikes are clipped, and the
    split gives each segment its own harmonic; shape and slope are measured without the cycle. Returns
    (split or None, slope per unit of ``xs``, shape or None, values without the cycle and spikes)."""
    wave = _wave(xs, values, period)
    flat = _clip([v - w for v, w in zip(values, wave)])
    series = [f + w for f, w in zip(flat, wave)]
    found = change_point(series, times=xs, period=period) if period else change_point(series)
    slope = theil_sen(flat, xs)
    shape = None
    if found is not None:
        shape = "step" if _step_sse(flat, found["index"]) < _line_sse(xs, flat) else "gradual"
    return found, slope, shape, flat


def _joint_flat(xs, values, k, period, rounds=20):
    """The values less a cycle fitted together with a step at ``k`` (alternating least squares): a whole-file fit
    alone absorbs part of the step and biases both levels. Spikes are clipped after the cycle is removed."""
    step = 0.0
    for _ in range(rounds):
        wave = _wave(xs, [v - (step if i >= k else 0.0) for i, v in enumerate(values)], period)
        rest = [v - w for v, w in zip(values, wave)]
        new = fmean(rest[k:]) - fmean(rest[:k])
        if abs(new - step) < 1e-9:
            break
        step = new
    return _clip(rest)


def _period(references):
    """The cycle length (in sampling intervals) of a sensor in the healthy references (``[(xs, values)]``): the median
    period over the files when at least half of them are seasonal (``changepoint.seasonal_period``), else None."""
    found = [seasonal_period(xs[:PERIOD_VALUES], values[:PERIOD_VALUES])["period"] for xs, values in references]
    periods = [p for p in found if p is not None]
    return median(periods) if periods and 2 * len(periods) >= len(found) else None


def _period_check(xs, values, found, period):
    """Whether the new file keeps the references' cycle, measured on its longer segment (a step would hide it):
    ``matches``, ``differs`` (another period), ``new_in_file`` (a cycle the references lack), ``not_found`` (no cycle
    in the segment), ``not_checked`` (the segment spans fewer than three of the references' periods, too short to
    tell) or ``none`` (no cycle anywhere, or too few values to tell)."""
    k = found["index"] if found else 0
    part = (xs[:k], values[:k]) if k >= len(values) - k else (xs[k:], values[k:])
    if period is not None and (not part[0] or part[0][-1] - part[0][0] < 3 * period):
        return "not_checked"
    seen = seasonal_period(part[0][:PERIOD_VALUES], part[1][:PERIOD_VALUES])["period"] if len(part[1]) >= 60 else None
    if period is None:
        return "new_in_file" if seen is not None else "none"
    if seen is None:
        return "not_found"
    return "matches" if abs(seen - period) <= PERIOD_TOLERANCE * period else "differs"


def _segment(points):
    values = [v for _, v in points]
    return {"mean": _r(fmean(values)), "sd": _r(pstdev(values)), "median": _r(median(values)),
            "records": [points[0][0] + 1, points[-1][0] + 1], "count": len(values)}


def _stamps(header, rows, clock):
    """The parsed timestamp of every record (None where there is none), or None without a time column."""
    if clock not in header:
        return None
    t = header.index(clock)
    return [parse_timestamp(row[t].strip()) if t < len(row) else None for row in rows]


def _placed(stamps):
    """``(order, elapsed)`` of the records by time, the elapsed time in median intervals (None without a step), or None
    when a record has no timestamp or only some have a time zone."""
    if not stamps or not all(s is not None for s in stamps) or len({s.tzinfo is not None for s in stamps}) != 1:
        return None
    order = sorted(range(len(stamps)), key=lambda k: stamps[k])
    ordered = [stamps[k] for k in order]
    steps = [d for d in ((b - a).total_seconds() for a, b in zip(ordered, ordered[1:])) if d > 0]
    unit = median(steps) if steps else None
    return order, [(s - ordered[0]).total_seconds() / unit for s in ordered] if steps else None


def _clock(header, rows, clock):
    """``(stamps, placement of all records)`` for ``_series``, once for all columns of a file."""
    stamps = _stamps(header, rows, clock)
    return stamps, None if stamps is None else _placed(stamps)


def _series(header, rows, column, clock, times=None):
    """``([(record index, value)], stamps, order, xs)``: in time order when every used record has a timestamp, else in
    record order. ``xs`` places each value in time (elapsed seconds over the median interval) or at its record
    index, so a missing or inserted record does not shift the phase of a cycle. ``times`` is ``_clock`` of the file,
    for a caller that reads several of its columns."""
    j = header.index(column)
    parsed, placed = _clock(header, rows, clock) if times is None else times
    points = []
    for i, row in enumerate(rows):
        cell = row[j].strip() if j < len(row) else ""
        if kind_of(cell) in ("integer", "decimal"):
            points.append((i, float(cell)))
    stamps = [None] * len(points) if parsed is None else [parsed[i] for i, _ in points]
    if len(points) < len(rows):  # some records have no value here: the others are placed on their own
        placed = _placed(stamps)
    if placed is not None:
        order, elapsed = placed
        points, stamps = [points[k] for k in order], [stamps[k] for k in order]
        if elapsed is not None:
            return points, stamps, "timestamps", elapsed
    return points, [None] * len(points), "records", [float(i) for i, _ in points]


def _evidence(value, threshold, ceiling, period_check="none"):
    if value is None or value < threshold:
        return "insufficient"
    if period_check in UNCERTAIN_PERIODS:
        return "uncertain"
    if ceiling is None:
        return "unchecked"
    return "strong" if value > REFERENCE_MARGIN * ceiling else "within_reference"


def _ceilings(references, ref_sd, period):
    """Largest split statistic and absolute drift (reference sd) over the reference files (``[(xs, values)]``), or
    None without them."""
    statistics, drifts = [], []
    for xs, values in references:
        found, slope, _, _ = _measure(xs, values, period)
        statistics.append(found["statistic"] if found else 0.0)
        drifts.append(abs(slope * (xs[-1] - xs[0])) / ref_sd if slope is not None else 0.0)
    return (max(statistics), max(drifts)) if statistics else (None, None)


def describe(baseline, payload, references=()):
    """Change point and drift evidence for every numeric sensor of ``payload`` that the baseline also measures."""
    header, rows = read_table(payload)
    parsed_refs = [read_table(r) for r in references]
    clock = baseline.get("time_column")
    times, ref_times = _clock(header, rows, clock), [_clock(h, r, clock) for h, r in parsed_refs]
    columns, skipped = [], []
    for column in [n for n in header if n in baseline["numeric"]][:MAX_COLUMNS]:
        ref_sd = baseline["numeric"][column]["sd"]
        points, stamps, order, xs = _series(header, rows, column, clock, times)
        values = [v for _, v in points]
        if len(values) < MIN_VALUES:
            skipped.append({"column": column, "reason": "too_few_values"})
            continue
        if not ref_sd:
            skipped.append({"column": column, "reason": "constant_reference"})
            continue
        healthy = [_series(h, r, column, clock, t) for (h, r), t in zip(parsed_refs, ref_times) if column in h]
        healthy = [(ref_xs, [v for _, v in ref_points]) for ref_points, _, _, ref_xs in healthy if len(ref_points) >= MIN_VALUES]
        period = _period(healthy)
        found, slope, shape, flat = _measure(xs, values, period)
        quarter = len(flat) // 4
        quarters = [_r(fmean(flat[q * quarter:(q + 1) * quarter if q < 3 else len(flat)])) for q in range(4)]
        checked = _period_check(xs, values, found, period)
        stat_ceiling, drift_ceiling = _ceilings(healthy, ref_sd, period)
        change = None
        if found is not None:
            k = found["index"]
            if period:
                flat = _joint_flat(xs, values, k, period)
            flat = list(zip((i for i, _ in points), flat))  # segment statistics without the cycle and spikes
            before, after = _segment(flat[:k]), _segment(flat[k:])
            shift = after["mean"] - before["mean"]
            # How far the level may move inside each side (upper bound), against the step itself.
            inside = [_side_change_bound(xs[a:b], [v for _, v in part])
                      for part, (a, b) in ((flat[:k], (0, k)), (flat[k:], (k, len(xs))))]
            flat_sides = bool(shift) and max(inside) <= FLAT_SIDES * abs(shift)
            change = {"record": points[k][0] + 1, "timestamp": stamps[k].isoformat() if stamps[k] else None,
                      "before": before, "after": after, "mean_shift": _r(shift), "mean_shift_sd": _r(shift / ref_sd),
                      "median_shift": _r(after["median"] - before["median"]),
                      "sd_ratio": _r(after["sd"] / before["sd"]) if before["sd"] else None,
                      "statistic": found["statistic"], "reference_ceiling": _r(stat_ceiling),
                      "shape": shape, "within_side_change": _r(max(inside)), "flat_sides": flat_sides,
                      "evidence": _evidence(found["statistic"], CLEAR_STATISTIC, stat_ceiling, checked)}
        total = None if slope is None else slope * (xs[-1] - xs[0])
        total_sd = None if total is None else total / ref_sd
        drift_evidence = _evidence(None if total_sd is None else abs(total_sd), DRIFT_MIN_SD, drift_ceiling, checked)
        if shape == "step" and drift_evidence not in ("insufficient", "uncertain"):
            drift_evidence = "step"
        columns.append({"column": column, "values": len(values), "order": order, "seasonal_period": period,
                        "period_check": checked, "quarter_means": quarters, "change": change,
                        "drift": {"slope_per_record": _r(slope, 9), "total": _r(total), "total_sd": _r(total_sd),
                                  "reference_ceiling_sd": _r(drift_ceiling), "evidence": drift_evidence}})
    return {"version": VERSION, "methods": {"change": CHANGE_METHOD, "drift": DRIFT_METHOD},
            "thresholds": {"clear_statistic": CLEAR_STATISTIC, "drift_min_sd": DRIFT_MIN_SD, "flat_sides": FLAT_SIDES,
                           "reference_margin": REFERENCE_MARGIN, "clip_mad": CLIP_MAD, "clip_window": CLIP_WINDOW, "min_values": MIN_VALUES,
                           "period_tolerance": PERIOD_TOLERANCE,
                           "min_segment": MIN_SEGMENT},
            "references": len(parsed_refs), "columns": columns, "not_evaluated": skipped, "statement": STATEMENT}


def flagged(described):
    """Sensors with strong change or drift evidence, as ``[(column, "change"|"drift")]``."""
    out = []
    for item in described["columns"]:
        if item["change"] and item["change"]["evidence"] == "strong":
            out.append((item["column"], "change"))
        if item["drift"]["evidence"] == "strong":
            out.append((item["column"], "drift"))
    return out

