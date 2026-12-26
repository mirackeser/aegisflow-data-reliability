# SPDX-License-Identifier: Apache-2.0
"""Sensor relationships: inferred from the references, declared by a person, and where the new file breaks them.

Every sensor is a node. An edge is one of two kinds, kept apart:

- ``inferred``: the two sensors moved together in the references (whole-reference \\|r\\| >= RELATED). Each reference file
  is cut into rolling windows; the share of its windows where the pair keeps that relation is the edge's *stability*,
  and the lowest to highest window correlation is the reference *band*. Only a stable edge (STABLE) is watched: an
  edge that already wanders in the references cannot be called broken in the new file.
- ``declared``: a rule in the sensor dictionary, written by a person. ``at_most`` says a sensor stays at or below
  another (plus a tolerance), optionally only while a third sensor is above a value (an operating condition);
  ``moves_with`` says in which direction two sensors are expected to move together.

What the new file gets, per edge:

- ``relationship``: an inferred edge whose window correlation leaves the whole reference band *and* is at least BROKEN
  from the reference median, in PERSIST windows or more in a row. It is reported with its first and last record.
- ``physical``: records that break an ``at_most`` rule, each with the amount above the limit.
- ``declared_relationship``: a ``moves_with`` rule whose window correlation has the opposite sign with \\|r\\| >= BROKEN
  in PERSIST windows in a row.
- ``insufficient``: a pair or rule without enough values to say anything. This is never a finding.

Correlation describes how two sensors move together, not which one causes the other; a broken relation says that one
of the two (or the time alignment between them) changed, not which. The thresholds are fixed here, before any
measurement, and are not tuned on evaluation output. The files are only read.
"""
import math

from .pipeline import InputRejected
from .sensor_team import BROKEN, MAX_SENSORS, MIN_PAIR_VALUES, RELATED, _number, _numeric_columns, _table

VERSION = "relations-v1"
WINDOW, STEP_SHARE, MAX_WINDOWS, STABLE, PERSIST, LISTED = 60, 0.5, 200, 0.8, 2, 20
KINDS = ("at_most", "moves_with")
MAX_RULES, MAX_NAME = 50, 120


def _series(columns, name):
    return [_number(v) for v in columns[name]]


def _r(xs, ys, start, end):
    """Pearson r over records [start, end) where both values are numbers, or None when fewer than MIN_PAIR_VALUES or a
    side is constant."""
    pairs = [(x, y) for x, y in zip(xs[start:end], ys[start:end]) if x is not None and y is not None]
    n = len(pairs)
    if n < MIN_PAIR_VALUES:
        return None
    mx, my = sum(x for x, _ in pairs) / n, sum(y for _, y in pairs) / n
    sxx = sum((x - mx) ** 2 for x, _ in pairs)
    syy = sum((y - my) ** 2 for _, y in pairs)
    if sxx == 0 or syy == 0:
        return None
    return max(-1.0, min(1.0, sum((x - mx) * (y - my) for x, y in pairs) / math.sqrt(sxx * syy)))


def window_size(records):
    """WINDOW records, or more for a long file, so that half-window steps give at most MAX_WINDOWS windows."""
    return max(WINDOW, -(-records // (MAX_WINDOWS // 2)))


def windows(records, size=None):
    """(start, end) of the rolling windows of a file: ``size`` records (``window_size`` of the file by default), moved
    by half a window or more, so that there are at most MAX_WINDOWS; a last window ends at the last record. A file
    shorter than one window has none. The new file uses the references' size: a shorter window would make its
    correlations noisier than the reference band and raise false alarms."""
    size = size or window_size(records)
    step = max(int(size * STEP_SHARE), -(-max(0, records - size) // (MAX_WINDOWS - 1)))
    spans = [(s, s + size) for s in range(0, records - size + 1, step)]
    if spans and spans[-1][1] < records:
        spans.append((records - size, records))
    return spans


def _runs(flags):
    """Runs of consecutive True as (first index, last index), at least PERSIST long."""
    runs, start = [], None
    for i, flag in enumerate([*flags, False]):
        if flag and start is None:
            start = i
        elif not flag and start is not None:
            if i - start >= PERSIST:
                runs.append((start, i - 1))
            start = None
    return runs


def _round(value, digits=4):
    return None if value is None else round(value, digits)


def _interval(spans, run, values):
    first, last = run
    inside = sorted(values[first:last + 1])  # a flagged window always has a value
    return {"first_record": spans[first][0] + 1, "last_record": spans[last][1], "windows": last - first + 1,
            "median_r": _round(inside[len(inside) // 2])}


def _infer(ref_tables, a, b, size):
    """The inferred edge of a pair in the references, or None when they are not related."""
    series = [(_series(columns, a), _series(columns, b)) for columns in ref_tables]
    pooled_x, pooled_y = [x for xs, _ in series for x in xs], [y for _, ys in series for y in ys]
    whole = _r(pooled_x, pooled_y, 0, len(pooled_x))
    if whole is None or abs(whole) < RELATED:
        return None
    values = [_r(xs, ys, s, e) for xs, ys in series for s, e in windows(len(xs), size)]
    seen = [v for v in values if v is not None]
    sign = 1 if whole > 0 else -1
    kept = sum(1 for v in seen if v * sign >= RELATED)
    pairs = sum(1 for x, y in zip(pooled_x, pooled_y) if x is not None and y is not None)
    return {"a": a, "b": b, "source": "inferred", "directed": False, "r": _round(whole), "sign": sign,
            "stability": _round(kept / len(seen)) if seen else None, "windows": len(seen),
            "band": [_round(min(seen)), _round(max(seen))] if seen else None,
            "median_r": _round(sorted(seen)[len(seen) // 2]) if seen else None,
            "provenance": {"reference_files": len(ref_tables), "values": pairs}}


def _watch_inferred(edge, cur, size):
    xs, ys = _series(cur, edge["a"]), _series(cur, edge["b"])
    spans = windows(len(xs), size)
    values = [_r(xs, ys, s, e) for s, e in spans]
    edge["current_r"], edge["broken"] = _round(_r(xs, ys, 0, len(xs))), False
    if edge["stability"] is None or edge["stability"] < STABLE or not spans:
        edge["watched"] = False
        return None, {"a": edge["a"], "b": edge["b"], "source": "inferred",
                      "reason": "no_window" if not spans or edge["stability"] is None else "unstable_in_references",
                      "stability": edge["stability"]}
    edge["watched"] = True
    low, high = edge["band"]
    flags = [v is not None and (v < low or v > high) and abs(v - edge["median_r"]) >= BROKEN for v in values]
    runs = _runs(flags)
    edge["broken"] = bool(runs)
    if not runs:
        return None, None
    return {"category": "relationship", "a": edge["a"], "b": edge["b"], "source": "inferred",
            "reference": {"median_r": edge["median_r"], "band": edge["band"], "stability": edge["stability"]},
            "intervals": [_interval(spans, run, values) for run in runs[:LISTED]],
            "windows_checked": sum(v is not None for v in values)}, None


def rule(column, item):
    """One declared rule of ``column``'s dictionary entry, validated."""
    if type(item) is not dict or item.get("kind") not in KINDS:
        raise InputRejected("A rule has a kind: at_most or moves_with")
    other = item.get("other")
    if type(other) is not str or not other.strip() or len(other) > MAX_NAME or other == column:
        raise InputRejected("A rule names another sensor")
    if item["kind"] == "at_most":
        if not set(item) <= {"kind", "other", "tolerance", "when"}:
            raise InputRejected("An at_most rule has other, an optional tolerance and an optional condition")
        tolerance = item.get("tolerance", 0)
        if type(tolerance) not in (int, float) or not math.isfinite(tolerance) or not 0 <= tolerance <= 1e15:
            raise InputRejected("A tolerance is a finite number of at least 0")
        out = {"kind": "at_most", "sensor": column, "other": other, "tolerance": tolerance}
        when = item.get("when")
        if when is not None:
            if type(when) is not dict or set(when) != {"column", "above"} or type(when["column"]) is not str \
                    or not when["column"].strip() or len(when["column"]) > MAX_NAME \
                    or type(when["above"]) not in (int, float) or not math.isfinite(when["above"]):
                raise InputRejected("A condition is {column, above}: the rule applies while that sensor is above the value")
            out["when"] = {"column": when["column"], "above": when["above"]}
        return out
    if not set(item) <= {"kind", "other", "sign"} or item.get("sign") not in ("positive", "negative"):
        raise InputRejected("A moves_with rule has other and a sign: positive or negative")
    return {"kind": "moves_with", "sensor": column, "other": other, "sign": item["sign"]}


def rules_from(labels):
    """The declared rules of a sensor dictionary ``{column: {..., "rules": [...]}}``, validated, in column order."""
    out = []
    for column in sorted(labels or {}):
        for item in (labels[column] or {}).get("rules", ()):
            out.append(rule(column, item))
    if len(out) > MAX_RULES:
        raise InputRejected("The dictionary holds at most %d rules" % MAX_RULES)
    return out


def _at_most(rule, columns):
    """Records (1-based) where ``sensor`` > ``other`` + tolerance, while the condition holds."""
    names = [rule["sensor"], rule["other"]] + ([rule["when"]["column"]] if "when" in rule else [])
    if any(n not in columns for n in names):
        return None
    xs, ys = _series(columns, rule["sensor"]), _series(columns, rule["other"])
    gate = _series(columns, rule["when"]["column"]) if "when" in rule else None
    checked, broken = 0, []
    for i, (x, y) in enumerate(zip(xs, ys)):
        if x is None or y is None or (gate is not None and (gate[i] is None or gate[i] <= rule["when"]["above"])):
            continue
        checked += 1
        excess = x - y - rule["tolerance"]
        if excess > 0:
            broken.append((i + 1, excess))
    return checked, broken


def _check_at_most(rule, ref_tables, cur, size):
    current = _at_most(rule, cur)
    if current is None or current[0] == 0:
        return None, {**rule, "reason": "missing_sensor" if current is None else "no_record_in_condition"}
    checked, broken = current
    if not broken:
        return None, None
    in_refs = [r for r in (_at_most(rule, t) for t in ref_tables) if r is not None]
    return {"category": "physical", **rule, "checked": checked, "broken": len(broken),
            "first_record": broken[0][0], "last_record": broken[-1][0],
            "largest_excess": _round(max(e for _, e in broken), 6), "records": [r for r, _ in broken[:LISTED]],
            "references_broken": sum(len(b) for _, b in in_refs) if in_refs else None}, None


def _check_moves_with(rule, ref_tables, cur, size):
    if rule["sensor"] not in cur or rule["other"] not in cur:
        return None, {**rule, "reason": "missing_sensor"}
    xs, ys = _series(cur, rule["sensor"]), _series(cur, rule["other"])
    spans = windows(len(xs), size)
    values = [_r(xs, ys, s, e) for s, e in spans]
    if not any(v is not None for v in values):
        return None, {**rule, "reason": "no_window"}
    sign = 1 if rule["sign"] == "positive" else -1
    runs = _runs([v is not None and v * sign <= -BROKEN for v in values])
    ref_r = [_r(_series(t, rule["sensor"]), _series(t, rule["other"]), 0, len(t[rule["sensor"]]))
             for t in ref_tables if rule["sensor"] in t and rule["other"] in t]
    ref_r = [v for v in ref_r if v is not None]
    if not runs:
        return None, None
    return {"category": "declared_relationship", **rule, "intervals": [_interval(spans, run, values) for run in runs[:LISTED]],
            "windows_checked": sum(v is not None for v in values),
            # When the references themselves go the other way, the rule may be wrong, not the new file.
            "references_agree": all(v * sign > 0 for v in ref_r) if ref_r else None}, None


ATTRIBUTION = ("sensor", "flagged", "between")


def attribute(described, investigation, flagged=()):
    """What the single-sensor checks said about the two sensors of each finding of ``described``, in its order.

    ``investigation`` is the hypothesis record (``hypotheses.investigate``) of the same file; ``flagged`` lists the
    sensors with strong change or drift evidence (``segments.flagged``). Per finding, the status is ``sensor`` when a
    fixed probe supports a mechanism on one of its sensors, ``flagged`` when one of them has a single-sensor finding
    but no supported mechanism, and ``between`` when neither has anything: then what changed is the relation itself,
    the time alignment of the two sensors or the process, and these data cannot tell which.
    """
    supported, marked = {}, set(flagged)
    for hyp in investigation["hypotheses"]:
        if hyp["status"] == "supported" and hyp["column"] is not None:
            supported.setdefault(hyp["column"], set()).add(hyp["mechanism"])
    marked.update(obs["column"] for obs in investigation["observations"] if obs["column"] is not None)
    out = []
    for finding in described["findings"]:
        pair = (finding["a"], finding["b"]) if finding["category"] == "relationship" else (finding["sensor"], finding["other"])
        sensors = [{"sensor": s, "mechanisms": sorted(supported[s])} for s in pair if s in supported]
        rest = [s for s in pair if s in marked and s not in supported]
        out.append({"a": pair[0], "b": pair[1], "category": finding["category"],
                    "status": "sensor" if sensors else "flagged" if rest else "between", "sensors": sensors,
                    "flagged": rest})
    return out


def describe(references, payload, labels=None):
    """The relation graph of ``payload`` against its reference files, with the dictionary's declared rules."""
    if not references:
        raise InputRejected("Sensor relations need the reference files")
    rules = rules_from(labels)
    header, _, cur = _table(payload)
    ref_tables = [_table(reference)[2] for reference in references]
    lengths = [len(next(iter(t.values()), ())) for t in ref_tables]
    size = window_size(max(lengths))
    shared = [n for n in _numeric_columns(header, cur) if all(n in t for t in ref_tables)][:MAX_SENSORS]
    edges, findings, insufficient = [], [], []
    for i, a in enumerate(shared):
        for b in shared[i + 1:]:
            edge = _infer(ref_tables, a, b, size)
            if edge is None:
                continue
            finding, short = _watch_inferred(edge, cur, size)
            edges.append(edge)
            findings += [finding] if finding else []
            insufficient += [short] if short else []
    for declared in rules:
        check = _check_at_most if declared["kind"] == "at_most" else _check_moves_with
        finding, short = check(declared, ref_tables, cur, size)
        edges.append({"a": declared["sensor"], "b": declared["other"], "source": "declared", "kind": declared["kind"],
                      "directed": declared["kind"] == "at_most", "broken": finding is not None, "checked": short is None})
        findings += [finding] if finding else []
        insufficient += [short] if short else []
    return {"version": VERSION, "sensors": shared, "edges": edges, "findings": findings, "insufficient": insufficient,
            "rules": {"related": RELATED, "broken": BROKEN, "window": size, "max_windows": MAX_WINDOWS,
                      "stable": STABLE, "persist": PERSIST, "min_values": MIN_PAIR_VALUES},
            "statement": "Correlation shows how sensors move together, not which one causes the other."}
