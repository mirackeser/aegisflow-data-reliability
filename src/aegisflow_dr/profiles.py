# SPDX-License-Identifier: Apache-2.0
"""Context profiles: what a sensor usually reads at this hour, on this weekday, in this month or in this operating mode.

The fixed comparison puts all reference values of a sensor into one distribution. When the level follows the time of day
or an operating mode, that goes wrong in two ways: a fault smaller than the daily swing disappears in it, and a file that
covers another part of the day, or more hours in one mode, looks changed although every reading is right. This module
learns the usual level per context from the same references and judges the new file against that. It is shown beside
the fixed comparison and never replaces it or the references.

- **Contexts.** ``hour`` (of the day), ``weekday``, ``month`` and ``mode:<column>`` for a column with two to MAX_MODES
  different values. A slot (one hour, one weekday, one mode) counts only when the references show it at least REPEATS
  times on separate occasions (days, weeks, years, stretches of the mode) and with MIN_SLOT values: what was seen once is
  not a pattern. A yearly pattern therefore needs references from two years.
- **Does the context matter?** Each reference file (or half of a single one) is predicted from the others. A context is
  used when it cuts the held-out squared error by at least MIN_GAIN; a second one when it does so again with the rest.
  The usual level is a sum of medians: the overall one plus one offset per slot, so single spikes do not move it.
- **Does the new file keep to it?** In rolling windows the median of measured minus usual is compared with ``limit`` =
  MARGIN times the largest such median in any held-out reference window; PERSIST windows in a row are a departure (all
  windows when the file has fewer). Its first record is that of the first such window, so it can be up to one window
  early. Records in a slot that the references do not show are not judged and are named.

A departure is evidence, not a verdict. The constants were fixed before the measurement (``profiles_eval``). Times are
used as written in the file. At most MAX_ROWS records of a file are read, evenly spaced; the files are not changed.
"""
from statistics import median

from .pipeline import InputRejected
from .relations import PERSIST, _round, _runs, _series, window_size, windows
from .sensor_team import _numeric_columns, _table, _times

VERSION = "profiles-v1"
MAX_SENSORS, MAX_MODES, MAX_CONTEXTS, MAX_ROWS, MAX_FOLDS = 8, 6, 2, 10_000, 5
MIN_SLOT, REPEATS, MIN_GAIN, MARGIN, MIN_VALUES, MIN_WINDOW = 5, 2, 0.1, 1.5, 60, 20
CLOCKS = {"hour": (lambda t: t.hour, lambda t: t.date()),
          "weekday": (lambda t: t.weekday(), lambda t: t.isocalendar()[:2]),
          "month": (lambda t: t.month, lambda t: t.year)}
LISTED = 20


def _time_column(header, columns):
    """The first column in which at least 90% of the cells are timestamps, or None."""
    for name in header:
        times = _times(columns[name])
        if sum(t is not None for t in times) >= 0.9 * len(times):
            return name
    return None


def _modes(raws, header, time_column):
    """The columns that can be an operating mode: two to MAX_MODES different values in the references together."""
    out = []
    for name in header:
        if name == time_column or any(name not in raw for raw in raws):
            continue
        seen = {v.strip() for raw in raws for v in raw[name] if v.strip()}
        if 2 <= len(seen) <= MAX_MODES:
            out.append(name)
    return out


def _slots(raw, time_column, modes, file):
    """{context: [(slot, occasion) or None per record]} of one file."""
    out = {}
    times = _times(raw[time_column]) if time_column else []
    for name, (slot, occasion) in CLOCKS.items():
        if times:
            out[name] = [None if t is None else (slot(t), occasion(t)) for t in times]
    for name in modes:
        stretch, before, marks = 0, None, []
        for cell in raw[name]:
            value = cell.strip()
            stretch += value != before
            before = value
            marks.append((value, (file, stretch)) if value else None)
        out["mode:" + name] = marks
    return out


def _offsets(rows, context):
    """{slot: the median of what is left of the values there} for the slots seen often enough; rows are (rest, slots)."""
    seen = {}
    for rest, slots in rows:
        mark = slots[context]
        if mark is not None:
            values, occasions = seen.setdefault(mark[0], ([], set()))
            values.append(rest)
            occasions.add(mark[1])
    return {slot: median(values) for slot, (values, occasions) in seen.items()
            if len(values) >= MIN_SLOT and len(occasions) >= REPEATS}


def _fit(rows, contexts):
    """(overall median, [(context, {slot: offset})]) of rows (value, slots)."""
    base = median(v for v, _ in rows)
    rows, parts = [(v - base, s) for v, s in rows], []
    for context in contexts:
        offsets = _offsets(rows, context)
        parts.append((context, offsets))
        rows = [(v - offsets[s[context][0]], s) for v, s in rows if s[context] is not None and s[context][0] in offsets]
    return base, parts


def _usual(model, slots):
    """The usual level in these slots, or None when the references do not show one of them."""
    level, parts = model
    for context, offsets in parts:
        mark = slots[context]
        if mark is None or mark[0] not in offsets:
            return None
        level += offsets[mark[0]]
    return level


def _gaps(model, rows):
    out = []
    for row in rows:
        usual = None if row is None else _usual(model, row[1])
        out.append(None if usual is None else row[0] - usual)
    return out


def _folds(files):
    """(rows to learn from, rows to predict) pairs: up to MAX_FOLDS groups of files, or the halves of a single file."""
    if len(files) == 1:
        half = len(files[0]) // 2
        files = [files[0][:half], files[0][half:]]
    count = min(MAX_FOLDS, len(files))
    return [([r for i, f in enumerate(files) if i % count != k for r in f if r], [f for i, f in enumerate(files) if i % count == k])
            for k in range(count)]


def _error(folds, contexts, against):
    """(squared held-out error with ``contexts``, with ``against``) over the records that both can predict."""
    ours = theirs = 0.0
    for learn, held in folds:
        a, b = _fit(learn, contexts), _fit(learn, against)
        for rows in held:
            for x, y in zip(_gaps(a, rows), _gaps(b, rows)):
                if x is not None and y is not None:
                    ours, theirs = ours + x * x, theirs + y * y
    return ours, theirs


def _choose(folds, candidates):
    """The contexts that help to predict reference values that were not learned from, the most useful one first."""
    chosen, gains = [], []
    while len(chosen) < MAX_CONTEXTS:
        best = None
        for name in candidates:
            if name in chosen:
                continue
            ours, theirs = _error(folds, chosen + [name], chosen)
            gain = 1 - ours / theirs if theirs > 0 else 0.0
            if gain >= MIN_GAIN and (best is None or gain > best[0]):
                best = (gain, name)
        if best is None:
            break
        gains.append(best[0])
        chosen.append(best[1])
    return chosen, gains


def _levels(gaps, spans):
    """The median gap of each window, None where less than half of its records have one."""
    out = []
    for start, end in spans:
        seen = [g for g in gaps[start:end] if g is not None]
        out.append(median(seen) if seen and 2 * len(seen) >= end - start else None)
    return out


def _judge(gaps, limit, size):
    """(status, departures as (first, last) positions with the median gap)."""
    spans = windows(len(gaps), size)
    levels = _levels(gaps, spans)
    if all(v is None for v in levels):
        return "not_judged", []
    out = []
    for sign in (1, -1):
        over = [v is not None and sign * v > limit for v in levels]
        runs = _runs(over) if len(over) >= PERSIST else [(0, len(over) - 1)] if all(over) else []
        for first, last in runs:
            start, end = spans[first][0], spans[last][1]
            out.append((start, end - 1, median(g for g in gaps[start:end] if g is not None)))
    return "departs" if out else "agrees", sorted(out)


def _table_of(files, new, context):
    """Per slot of ``context``: the usual middle and range in the references and the middle in the new file."""
    def by_slot(rows):
        out = {}
        for row in rows:
            if row and row[1][context] is not None:
                out.setdefault(row[1][context][0], []).append(row[0])
        return {slot: sorted(values) for slot, values in out.items()}
    before, after = by_slot([r for f in files for r in f]), by_slot(new)
    out = []
    for slot in sorted(set(before) | set(after)):
        old, now = before.get(slot, []), after.get(slot, [])
        out.append({"slot": slot, "count": len(old), "median": _round(median(old), 6) if old else None,
                    "low": _round(old[int(0.05 * (len(old) - 1))], 6) if old else None,
                    "high": _round(old[int(0.95 * (len(old) - 1))], 6) if old else None,
                    "now": _round(median(now), 6) if now else None, "now_count": len(now)})
    return out


def _sensor(name, files, new, candidates, size, step):
    known = [r for f in files for r in f if r]
    folds = _folds(files)
    if any(len(learn) < MIN_VALUES for learn, _ in folds):
        return {"sensor": name, "status": "no_profile", "reason": "too_few_records"}
    contexts, gains = _choose(folds, [c for c in candidates if c != "mode:" + name])
    if not contexts:
        return {"sensor": name, "status": "no_profile", "reason": "no_pattern"}
    peaks = []
    for learn, held in folds:
        model = _fit(learn, contexts)
        for rows in held:
            peaks += [abs(v) for v in _levels(_gaps(model, rows), windows(len(rows), size)) if v is not None]
    if not peaks:
        return {"sensor": name, "status": "no_profile", "reason": "no_window"}
    limit, model = MARGIN * max(peaks), _fit(known, contexts)
    gaps = _gaps(model, new)
    status, departures = _judge(gaps, limit, size)
    unseen = {}
    for context, offsets in model[1]:
        missing = {r[1][context][0] for r in new if r and r[1][context] is not None} - set(offsets)
        if missing:
            unseen[context] = sorted(missing)
    return {"sensor": name, "status": status, "contexts": contexts, "gains": [_round(g) for g in gains], "limit": _round(limit, 6),
            "departures": [{"first_record": a * step + 1, "last_record": b * step + 1, "gap": _round(g, 6)} for a, b, g in departures[:LISTED]],
            "judged": sum(g is not None for g in gaps), "readings": sum(r is not None for r in new), "unseen": unseen,
            "slots": _table_of(files, new, contexts[0])}


def describe(references, payload):
    """The context profiles of the sensors of ``payload``, learned from ``references``."""
    if not references:
        raise InputRejected("A context profile needs the reference files")
    header, _, raw = _table(payload)
    raws = [_table(reference)[2] for reference in references]
    step = max(1, max(-(-len(next(iter(r.values()))) // MAX_ROWS) for r in raws + [raw]))
    raw, raws = {n: v[::step] for n, v in raw.items()}, [{n: v[::step] for n, v in r.items()} for r in raws]
    time_column = _time_column(header, raw)
    if any(time_column not in r or _time_column([time_column], r) is None for r in raws):
        time_column = None
    modes = _modes(raws, header, time_column)
    names = [n for n in _numeric_columns(header, raw) if all(n in r for r in raws)]
    names = [n for n in names if any(v is not None for r in raws for v in _series(r, n))]
    modes_of = [_slots(r, time_column, modes, i) for i, r in enumerate(raws + [raw])]
    candidates = list(modes_of[-1])
    marks = [[{c: m[c][i] for c in candidates} for i in range(len(next(iter(r.values()))))] for m, r in zip(modes_of, raws + [raw])]
    sensors_all = [n for n in names if n not in modes]
    cut, names = max(0, len(sensors_all) - MAX_SENSORS), sensors_all[:MAX_SENSORS]
    records = len(marks[-1])
    size = max(MIN_WINDOW, min(window_size(max(len(m) for m in marks[:-1])), records))
    sensors = []
    for name in names:
        rows = [[None if v is None else (v, s) for v, s in zip(_series(r, name), m)] for r, m in zip(raws + [raw], marks)]
        sensors.append(_sensor(name, rows[:-1], rows[-1], candidates, size, step))
    return {"version": VERSION, "sensors": sensors, "time_column": time_column, "modes": modes, "records": records, "step": step, "cut": cut,
            "rules": {"min_gain": MIN_GAIN, "margin": MARGIN, "repeats": REPEATS, "min_slot": MIN_SLOT, "window": size},
            "statement": "The usual level per context comes from the references. It is shown beside the fixed comparison and replaces nothing."}
