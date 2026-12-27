# SPDX-License-Identifier: Apache-2.0
"""A data twin of each sensor: what the other sensors say it should read, learned from the references.

This is not a digital twin of a plant. It knows no physics and no equipment; it only knows how the sensors of the
healthy reference files went together. For each sensor that at least one other sensor follows (whole-reference
\\|r\\| >= RELATED), a least-squares model of up to MAX_INPUTS other sensors gives an *expected* value per record. The
model is a line unless adding the squares of the inputs cuts the held-out squared error by at least CURVE_GAIN.

- **Is there a twin at all?** Every reference value is also predicted by a model that did not see it (one reference
  file, or half of a single one, is held out in turn). Only a sensor whose held-out predictions explain at least
  MIN_EXPLAINED of its variance has a twin. The largest held-out gap in any window is the *ceiling*.
- **Where does the new file leave it?** In rolling windows (``relations.windows``) the root mean square of measured
  minus expected is compared with ``limit`` = MARGIN times the ceiling; PERSIST windows in a row are a departure. A
  record whose inputs lie outside what the references showed is not judged, and a window needs half of its records.
- **Which sensor is it?** One wrong sensor also disturbs the twins it feeds. So each departing sensor is left out in
  turn and the others are predicted without it. When all sensors that departed then agree again, and this holds for one
  sensor only, that sensor is ``isolated``. It takes at least three related sensors: with two, nobody can tell.
- **What if?** ``effects`` holds, per related pair, how the level of one sensor went with the level of another in the
  references: a slope over the means of LEVEL records (noise in single records would make it too flat) with a 95%
  interval from a delete-one-block jackknife. It says what the references showed at that level, not what happens when
  somebody turns a valve: when a third thing drives both, the two differ.
  ``smallest_shift`` is the constant offset of the sensor alone from which its twin would report a departure.

A departure is evidence, not a verdict: it does not change the result of the fixed checks. LEVEL and CURVE_GAIN were
added after the first and the second measurement, and each change was measured on new groups (``twin_eval``); the other
constants were fixed before any measurement. The files are only read.
"""
import math

from .pipeline import InputRejected
from .relations import _round, _runs, _series, window_size, windows
from .sensor_team import RELATED, _numeric_columns, _table

VERSION = "twin-v1"
MAX_SENSORS, MAX_INPUTS, MAX_FIT = 8, 4, 2000
MIN_EXPLAINED, MARGIN, MIN_ROWS = 0.5, 1.5, 60
CURVE_GAIN = 0.05
OUTSIDE = 0.1  # inputs may leave the references' range by this share of it before a record is not judged
RIDGE = 1e-6  # keeps two identical inputs solvable; far too small to move a normal fit
LEVEL, BLOCKS, T_95 = 20, 8, 2.365  # Student's t for 7 degrees of freedom
POINTS, LISTED = 240, 20


def _solve(matrix, vector):
    """Gaussian elimination with pivoting; the ridge on the diagonal keeps the pivots away from zero."""
    n = len(vector)
    rows = [list(matrix[i]) + [vector[i]] for i in range(n)]
    for i in range(n):
        pivot = max(range(i, n), key=lambda k: abs(rows[k][i]))
        rows[i], rows[pivot] = rows[pivot], rows[i]
        for k in range(i + 1, n):
            factor = rows[k][i] / rows[i][i]
            for j in range(i, n + 1):
                rows[k][j] -= factor * rows[i][j]
    out = [0.0] * n
    for i in reversed(range(n)):
        out[i] = (rows[i][n] - sum(rows[i][j] * out[j] for j in range(i + 1, n))) / rows[i][i]
    return out


def _fit(rows):
    """(means of the inputs, coefficients, mean of the target) of a least-squares fit; rows are (inputs, target)."""
    rows = rows[::-(-len(rows) // MAX_FIT)]
    n, k = len(rows), len(rows[0][0])
    means = [sum(x[j] for x, _ in rows) / n for j in range(k)]
    centre = sum(y for _, y in rows) / n
    scale = [math.sqrt(sum((x[j] - means[j]) ** 2 for x, _ in rows) / n) or 1.0 for j in range(k)]
    z = [[(x[j] - means[j]) / scale[j] for j in range(k)] for x, _ in rows]
    left = [[sum(r[a] * r[b] for r in z) + (RIDGE * n if a == b else 0) for b in range(k)] for a in range(k)]
    right = [sum(r[a] * (y - centre) for r, (_, y) in zip(z, rows)) for a in range(k)]
    return means, [c / s for c, s in zip(_solve(left, right), scale)], centre


def _predict(model, inputs):
    means, weights, centre = model
    return centre + sum(w * (x - m) for w, x, m in zip(weights, inputs, means))


def _rows(table, target, inputs, centres=None):
    """Per record (input values, target value), or None where one of them is not a number. With ``centres`` (a curved
    model) the squared distance of each input from its centre follows the inputs."""
    columns, out = [table[name] for name in inputs], []
    for i, y in enumerate(table[target]):
        x = [c[i] for c in columns]
        if y is None or any(v is None for v in x):
            out.append(None)
        else:
            out.append((x if centres is None else x + [(v - c) ** 2 for v, c in zip(x, centres)], y))
    return out


def _window_rms(gaps, spans):
    """The root mean square gap of each window, None where less than half of its records have one."""
    out = []
    for start, end in spans:
        seen = [g for g in gaps[start:end] if g is not None]
        out.append(math.sqrt(sum(g * g for g in seen) / len(seen)) if 2 * len(seen) >= end - start else None)
    return out


def _folds(rows_by_file):
    """(rows to learn from, rows to predict) pairs: each file in turn, or the two halves of a single file."""
    if len(rows_by_file) == 1:
        half = len(rows_by_file[0]) // 2
        rows_by_file = [rows_by_file[0][:half], rows_by_file[0][half:]]
    return [([r for j, other in enumerate(rows_by_file) if j != i for r in other if r], held)
            for i, held in enumerate(rows_by_file)]


def _pairs(tables, a, b):
    return [(x, y) for t in tables for x, y in zip(t[a], t[b]) if x is not None and y is not None]


def _moments(pairs):
    n = len(pairs)
    mx, my = sum(x for x, _ in pairs) / n, sum(y for _, y in pairs) / n
    return (n, mx, my, sum((x - mx) ** 2 for x, _ in pairs), sum((y - my) ** 2 for _, y in pairs),
            sum((x - mx) * (y - my) for x, y in pairs))


def _related(tables, names):
    """{(a, b): r} of the pairs that go together in the references."""
    out = {}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            pairs = _pairs(tables, a, b)
            if len(pairs) < MIN_ROWS:
                continue
            _, _, _, sxx, syy, sxy = _moments(pairs)
            r = sxy / math.sqrt(sxx * syy) if sxx > 0 and syy > 0 else 0.0
            if abs(r) >= RELATED:
                out[a, b] = out[b, a] = r
    return out


def _held_out(folds, size):
    """(gaps, measured values, window root mean squares) of the records that the model did not see."""
    gaps, values, peaks = [], [], []
    for learn, held in folds:
        model = _fit(learn)
        held_gaps = [None if r is None else r[1] - _predict(model, r[0]) for r in held]
        gaps += [g for g in held_gaps if g is not None]
        values += [r[1] for r in held if r]
        peaks += [v for v in _window_rms(held_gaps, windows(len(held_gaps), size)) if v is not None]
    return gaps, values, peaks


def _learn(tables, target, related, size, without=None):
    """The twin of ``target``, or the reason it has none."""
    inputs = sorted((b for a, b in related if a == target and b != without), key=lambda b: (-abs(related[target, b]), b))[:MAX_INPUTS]
    if not inputs:
        return {"sensor": target, "reason": "no_related_sensor"}
    by_file = [_rows(t, target, inputs) for t in tables]
    folds = _folds(by_file)
    if any(len(learn) < MIN_ROWS for learn, _ in folds):
        return {"sensor": target, "reason": "too_few_records"}
    rows = [x for r in by_file for x in r if x]
    centres = [sum(x[j] for x, _ in rows) / len(rows) for j in range(len(inputs))]
    line = _held_out(folds, size)
    curved_by_file = [_rows(t, target, inputs, centres) for t in tables]
    curve = _held_out(_folds(curved_by_file), size)
    curved = sum(g * g for g in curve[0]) <= (1 - CURVE_GAIN) * sum(g * g for g in line[0])
    gaps, values, peaks = curve if curved else line
    if curved:
        rows = [x for r in curved_by_file for x in r if x]
    centre = sum(values) / len(values)
    spread = sum((v - centre) ** 2 for v in values)
    explained = 1 - sum(g * g for g in gaps) / spread if spread > 0 else 0.0
    if explained < MIN_EXPLAINED or not peaks:
        return {"sensor": target, "reason": "not_explained" if explained < MIN_EXPLAINED else "no_window", "explained": _round(explained)}
    usual, limit = math.sqrt(sum(g * g for g in gaps) / len(gaps)), MARGIN * max(peaks)
    return {"sensor": target, "inputs": inputs, "model": _fit(rows), "centres": centres if curved else None, "explained": _round(explained),
            "usual_gap": usual, "limit": limit}


def _ranges(tables, names):
    out = {}
    for name in names:
        seen = [v for t in tables for v in t[name] if v is not None]
        room = OUTSIDE * (max(seen) - min(seen))
        out[name] = (min(seen) - room, max(seen) + room)
    return out


def _gaps(twin, table, ranges):
    """Measured minus expected per record of the new file; None where it cannot be judged."""
    def inside(values):
        return all(ranges[n][0] <= v <= ranges[n][1] for n, v in zip(twin["inputs"], values))
    return [r[1] - _predict(twin["model"], r[0]) if r and inside(r[0]) else None
            for r in _rows(table, twin["sensor"], twin["inputs"], twin["centres"])]


def _judge(twin, table, ranges, spans):
    """(status, departures, gaps) of a twin in the new file."""
    gaps = _gaps(twin, table, ranges)
    rms = _window_rms(gaps, spans)
    runs = _runs([v is not None and v > twin["limit"] for v in rms])
    if all(v is None for v in rms):
        return "not_judged", [], gaps
    departures = []
    for first, last in runs[:LISTED]:
        start, end = spans[first][0], spans[last][1]
        seen = [g for g in gaps[start:end] if g is not None]
        departures.append({"first_record": start + 1, "last_record": end, "mean_gap": _round(sum(seen) / len(seen), 6),
                           "rms_gap": _round(max(v for v in rms[first:last + 1] if v is not None), 6)})
    return "departs" if runs else "agrees", departures, gaps


def _isolate(tables, table, names, related, departing, ranges, spans, size):
    """The one departing sensor whose absence makes all the others agree, or None."""
    alone = []
    for suspect in departing:
        others = [n for n in names if n != suspect and (n, suspect) in related]
        checked = {}
        for name in others:
            twin = _learn(tables, name, related, size, without=suspect)
            checked[name] = _judge(twin, table, ranges, spans)[0] if "model" in twin else "none"
        agree = any(s == "agrees" for s in checked.values()) and "departs" not in checked.values()
        if agree and all(checked.get(n) == "agrees" for n in departing if n != suspect):
            alone.append(suspect)
    return alone[0] if len(alone) == 1 else None


def _effect(tables, a, b):
    """How the level of ``b`` went with the level of ``a`` in the references, with a block-jackknife interval."""
    pairs = []
    for table in tables:
        for start in range(0, len(table[a]) - LEVEL + 1, LEVEL):
            part = _pairs([{a: table[a][start:start + LEVEL], b: table[b][start:start + LEVEL]}], a, b)
            if 2 * len(part) >= LEVEL:
                pairs.append(_moments(part)[1:3])
    if len(pairs) < BLOCKS:
        return None
    n, _, _, sxx, _, sxy = _moments(pairs)
    if sxx <= 0:
        return None
    slope, slopes = sxy / sxx, []
    for k in range(BLOCKS):
        kept = pairs[:k * n // BLOCKS] + pairs[(k + 1) * n // BLOCKS:]
        _, _, _, kxx, _, kxy = _moments(kept)
        slopes.append(kxy / kxx if kxx > 0 else slope)
    mean = sum(slopes) / BLOCKS
    half = T_95 * math.sqrt((BLOCKS - 1) / BLOCKS * sum((s - mean) ** 2 for s in slopes))
    return {"from": a, "to": b, "slope": _round(slope, 8), "low": _round(slope - half, 8), "high": _round(slope + half, 8)}


def _points(measured, gaps):
    """At most POINTS (record, measured, expected) for drawing: of each stretch, the record with the largest gap."""
    n = len(measured)
    count, out = min(POINTS, n), []
    for k in range(count):
        part = range(k * n // count, (k + 1) * n // count)
        i = max(part, key=lambda j: -1.0 if gaps[j] is None else abs(gaps[j]))
        out.append([i + 1, _round(measured[i], 6), None if gaps[i] is None else _round(measured[i] - gaps[i], 6)])
    return out


def describe(references, payload):
    """The data twins of the sensors of ``payload``, learned from ``references``."""
    if not references:
        raise InputRejected("A sensor twin needs the reference files")
    header, _, raw = _table(payload)
    raw_refs = [_table(reference)[2] for reference in references]
    names = [n for n in _numeric_columns(header, raw) if all(n in t for t in raw_refs)]
    tables = [{n: _series(t, n) for n in names} for t in raw_refs]
    names = [n for n in names if any(v is not None for t in tables for v in t[n])]
    cut, names = max(0, len(names) - MAX_SENSORS), names[:MAX_SENSORS]
    table = {n: _series(raw, n) for n in names}
    size = window_size(max(len(next(iter(t.values()), ())) for t in raw_refs))
    records = len(next(iter(raw.values()), ()))
    spans, related, ranges = windows(records, size), _related(tables, names), _ranges(tables, names)
    sensors, departing = [], []
    for name in names:
        twin = _learn(tables, name, related, size)
        seen = [v for t in tables for v in t[name] if v is not None]
        level = {"mean": _round(sum(seen) / len(seen), 6), "min": _round(min(seen), 6), "max": _round(max(seen), 6)}
        if "model" not in twin:
            sensors.append({"sensor": name, "status": "no_twin", "reason": twin["reason"], "explained": twin.get("explained"), "reference": level})
            continue
        status, departures, gaps = _judge(twin, table, ranges, spans)
        departing += [name] if status == "departs" else []
        sensors.append({"sensor": name, "status": status, "inputs": twin["inputs"], "shape": "line" if twin["centres"] is None else "curve",
                        "explained": twin["explained"], "reference": level,
                        "usual_gap": _round(twin["usual_gap"], 6), "limit": _round(twin["limit"], 6), "departures": departures,
                        "smallest_shift": _round(math.sqrt(max(0.0, twin["limit"] ** 2 - twin["usual_gap"] ** 2)), 6),
                        "judged": sum(g is not None for g in gaps), "points": _points(table[name], gaps)})
    return {"version": VERSION, "sensors": sensors, "records": records, "cut": cut,
            "isolated": _isolate(tables, table, names, related, departing, ranges, spans, size),
            "effects": [e for e in (_effect(tables, a, b) for a, b in sorted(related)) if e],
            "rules": {"related": RELATED, "min_explained": MIN_EXPLAINED, "margin": MARGIN, "curve_gain": CURVE_GAIN,
                      "window": size, "max_inputs": MAX_INPUTS},
            "statement": "The twin shows what the references would lead one to expect, not what causes what."}
