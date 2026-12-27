# SPDX-License-Identifier: Apache-2.0
"""Sensor relationships: inferred from the references, declared by a person, and where the new file breaks them.

Every sensor is a node. An edge is one of two kinds, kept apart:

- ``inferred``: the two sensors moved together in the references (whole-reference \\|r\\| >= RELATED). Each reference file
  is cut into rolling windows; the share of its windows where the pair keeps that relation is the edge's *stability*,
  and the lowest to highest window correlation is the reference *band*. Only a stable edge (STABLE) is watched: an
  edge that already wanders in the references cannot be called broken in the new file.
- ``declared``: a rule in the sensor dictionary, written by a person. ``at_most`` says a sensor stays at or below
  another (plus a tolerance); ``range`` keeps one sensor between two values; ``rate`` limits how much one sensor
  changes from a record to the next; ``moves_with`` says in which direction two sensors are expected to move together;
  ``responds`` says that when one sensor steps up, another must move by a given amount within a number of records.
  The first three can hold only while another sensor is above or below a value (an operating mode), after a settling
  time in records. No rule is built in: the module knows no physics that a person did not write down.

What the new file gets, per edge:

- ``relationship``: an inferred edge whose window correlation leaves the whole reference band *and* is at least BROKEN
  from the reference median, in PERSIST windows or more in a row. It is reported with its first and last record.
- ``physical``: records that break an ``at_most``, ``range`` or ``rate`` rule, each with the amount beyond the limit. A
  step across a gap in the time column is not a rate.
- ``temporal``: steps of a ``responds`` rule that got no answer in time, each with how far the other sensor moved, how
  far it had to, and after how many records it did (None when it never did before the next step).
- ``declared_relationship``: a ``moves_with`` rule whose window correlation has the opposite sign with \\|r\\| >= BROKEN
  in PERSIST windows in a row.
- ``insufficient``: a pair or rule without enough values to say anything. This is never a finding.

A statistical anomaly of one sensor is not reported here: that is the reference comparison and the in-file checks.

Correlation describes how two sensors move together, not which one causes the other; a broken relation says that one
of the two (or the time alignment between them) changed, not which. The thresholds are fixed here, before any
measurement, and are not tuned on evaluation output. The files are only read.
"""
import math

from .pipeline import InputRejected
from .sensor_team import BROKEN, MAX_SENSORS, MIN_PAIR_VALUES, RELATED, _number, _numeric_columns, _table, _times

VERSION = "relations-v2"
WINDOW, STEP_SHARE, MAX_WINDOWS, STABLE, PERSIST, LISTED = 60, 0.5, 200, 0.8, 2, 20
KINDS = ("at_most", "range", "rate", "moves_with", "responds")
MAX_RULES, MAX_NAME, MAX_WAIT = 50, 120, 1000
# responds: the level before a step is the median of up to BEFORE values, at least BEFORE_MIN of them. rate: a step
# longer than GAP times the usual interval is a gap in the records, not a change from one record to the next.
BEFORE, BEFORE_MIN, GAP = 5, 3, 1.5
EXACT = 1e-9  # a value on its limit is not beyond it, whatever the rounding of a subtraction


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


def stability(ref_tables, a, b):
    """The share of reference windows in which a related pair is related, or None (not related, or no window)."""
    edge = _infer(ref_tables, a, b, window_size(max(len(t[a]) for t in ref_tables)))
    return edge and edge["stability"]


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


def _finite(value, low=-1e15):
    return type(value) in (int, float) and math.isfinite(value) and low <= value <= 1e15


def _count(value, low):
    return type(value) is int and low <= value <= MAX_WAIT


def _name(value):
    return type(value) is str and value.strip() != "" and len(value) <= MAX_NAME


def _condition(when):
    side = "below" if type(when) is dict and "below" in when else "above"
    if type(when) is not dict or set(when) - {"settle"} != {"column", side} or not _name(when["column"]) \
            or not _finite(when[side]) or not _count(when.get("settle", 0), 0):
        raise InputRejected("A condition is {column, above or below}, with an optional settling time in records")
    out = {"column": when["column"], side: when[side]}
    if when.get("settle"):
        out["settle"] = when["settle"]
    return out


_KEYS = {"at_most": {"other", "tolerance", "when"}, "range": {"min", "max", "when"}, "rate": {"max_change", "when"},
         "moves_with": {"other", "sign"}, "responds": {"other", "rise", "sign", "change", "within"}}


def rule(column, item):
    """One declared rule of ``column``'s dictionary entry, validated."""
    if type(item) is not dict or item.get("kind") not in KINDS:
        raise InputRejected("A rule has a kind: " + ", ".join(KINDS))
    kind = item["kind"]
    if not set(item) <= {"kind"} | _KEYS[kind]:
        raise InputRejected("A rule of kind %s has only: %s" % (kind, ", ".join(sorted(_KEYS[kind]))))
    out = {"kind": kind, "sensor": column}
    if "other" in _KEYS[kind]:
        if not _name(item.get("other")) or item["other"] == column:
            raise InputRejected("A rule names another sensor")
        out["other"] = item["other"]
    if "sign" in _KEYS[kind]:
        if item.get("sign") not in ("positive", "negative"):
            raise InputRejected("A rule of this kind has a sign: positive or negative")
        out["sign"] = item["sign"]
    if kind == "at_most":
        out["tolerance"] = item.get("tolerance", 0)
        if not _finite(out["tolerance"], 0):
            raise InputRejected("A tolerance is a finite number of at least 0")
    elif kind == "range":
        out.update({side: item[side] for side in ("min", "max") if item.get(side) is not None})
        if not ("min" in out or "max" in out) or not all(_finite(out[k]) for k in ("min", "max") if k in out) \
                or ("min" in out and "max" in out and out["min"] > out["max"]):
            raise InputRejected("A range has a lower or an upper limit, the lower one not above the upper one")
    elif kind == "rate":
        out["max_change"] = item.get("max_change")
        if not _finite(out["max_change"], 0):
            raise InputRejected("A rate has max_change: the largest change from one record to the next")
    elif kind == "responds":
        out.update({key: item.get(key) for key in ("rise", "change", "within")})
        if not (_finite(out["rise"], 0) and out["rise"] > 0 and _finite(out["change"], 0) and out["change"] > 0
                and _count(out["within"], 1)):
            raise InputRejected("A response has a rise and a change above 0, and within: 1 to %d records" % MAX_WAIT)
    if item.get("when") is not None:
        out["when"] = _condition(item["when"])
        if out["when"]["column"] == column and kind == "range":
            raise InputRejected("A range cannot depend on the sensor it limits")
    return out


def rules_from(labels):
    """The declared rules of a sensor dictionary ``{column: {..., "rules": [...]}}``, validated, in column order."""
    out = []
    for column in sorted(labels or {}):
        for item in (labels[column] or {}).get("rules", ()):
            out.append(rule(column, item))
    if len(out) > MAX_RULES:
        raise InputRejected("The dictionary holds at most %d rules" % MAX_RULES)
    return out


def _gate(rule, columns):
    """Per record, whether the rule's operating condition holds and has held for its settling time; None without one."""
    when = rule.get("when")
    if when is None:
        return None
    out, held = [], 0
    for v in _series(columns, when["column"]):
        inside = v is not None and (v > when["above"] if "above" in when else v < when["below"])
        held = held + 1 if inside else 0
        out.append(held > when.get("settle", 0))
    return out


def _joined(columns):
    """Per record, whether it directly follows the one before: False across a gap in the time column (the first column
    whose cells are all times). Without such a column every record follows the one before."""
    n = len(next(iter(columns.values()), ()))
    for values in columns.values():
        times = _times(values)
        if not n or any(t is None for t in times) or len({t.tzinfo is None for t in times}) > 1:
            continue
        steps = [(b - a).total_seconds() for a, b in zip(times, times[1:])]
        usual = sorted(steps)[len(steps) // 2] if steps else 0
        return [False] + [0 < step <= GAP * usual for step in steps]
    return [False] + [True] * (n - 1)


def _beyond(rule, columns):
    """(records checked, [(record, amount beyond the limit)]) of a rule on single records; None when a sensor is
    missing."""
    names = [rule["sensor"]] + [rule[k] for k in ("other",) if k in rule] + ([rule["when"]["column"]] if "when" in rule else [])
    if any(n not in columns for n in names):
        return None
    xs, gate = _series(columns, rule["sensor"]), _gate(rule, columns)
    if rule["kind"] == "at_most":
        amounts = [None if x is None or y is None else x - y - rule["tolerance"]
                   for x, y in zip(xs, _series(columns, rule["other"]))]
    elif rule["kind"] == "range":
        low, high = rule.get("min", -math.inf), rule.get("max", math.inf)
        amounts = [None if x is None else max(low - x, x - high) for x in xs]
    else:
        joined = _joined(columns)
        amounts = [None if not joined[i] or x is None or xs[i - 1] is None else abs(x - xs[i - 1]) - rule["max_change"]
                   for i, x in enumerate(xs)]
    checked = [(i + 1, a) for i, a in enumerate(amounts) if a is not None and (gate is None or gate[i])]
    return len(checked), [(i, a) for i, a in checked if a > EXACT]


def _check_beyond(rule, ref_tables, cur, size):
    current = _beyond(rule, cur)
    if current is None or current[0] == 0:
        return None, {**rule, "reason": "missing_sensor" if current is None else "no_record_in_condition"}
    checked, broken = current
    if not broken:
        return None, None
    in_refs = [r for r in (_beyond(rule, t) for t in ref_tables) if r is not None]
    return {"category": "physical", **rule, "checked": checked, "broken": len(broken),
            "first_record": broken[0][0], "last_record": broken[-1][0],
            "largest_excess": _round(max(e for _, e in broken), 6), "records": [r for r, _ in broken[:LISTED]],
            "references_broken": sum(len(b) for _, b in in_refs) if in_refs else None}, None


def _responses(rule, columns):
    """(steps decided, unanswered steps, steps undecided) of a ``responds`` rule; None when a sensor is missing.

    A step is a rise of at least ``rise`` from one record to the next. It is undecided when the level before it, or the
    records after it, are not there to judge."""
    if rule["sensor"] not in columns or rule["other"] not in columns:
        return None
    xs, ys = _series(columns, rule["sensor"]), _series(columns, rule["other"])
    steps = [i for i in range(1, len(xs)) if xs[i] is not None and xs[i - 1] is not None and xs[i] - xs[i - 1] >= rule["rise"]]
    sign, wait = 1 if rule["sign"] == "positive" else -1, rule["within"]
    decided, missed, undecided = 0, [], 0
    for step, after in zip(steps, steps[1:] + [len(xs)]):
        before = sorted(v for v in ys[max(0, step - BEFORE):step] if v is not None)
        if len(before) < BEFORE_MIN:
            undecided += 1
            continue
        level = before[len(before) // 2]
        moved = [None if y is None else sign * (y - level) for y in ys[step:after]]
        delay = next((k for k, m in enumerate(moved) if m is not None and m >= rule["change"] - EXACT), None)
        inside = [m for m in moved[:wait + 1] if m is not None]
        if delay is None or delay > wait:
            if len(moved) <= wait or 2 * len(inside) <= wait:
                undecided += 1
                continue
            missed.append({"record": step + 1, "moved": _round(max(inside), 6), "delay": delay})
        decided += 1
    return decided, missed, undecided


def _check_responds(rule, ref_tables, cur, size):
    current = _responses(rule, cur)
    if current is None or current[0] == 0:
        return None, {**rule, "reason": "missing_sensor" if current is None else "no_step"}
    decided, missed, undecided = current
    if not missed:
        return None, None
    in_refs = [r for r in (_responses(rule, t) for t in ref_tables) if r is not None]
    return {"category": "temporal", **rule, "checked": decided, "broken": len(missed), "undecided": undecided,
            "first_record": missed[0]["record"], "last_record": missed[-1]["record"], "steps": missed[:LISTED],
            "references_broken": sum(len(m) for _, m, _ in in_refs) if in_refs else None}, None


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
        pair = [finding["a"], finding["b"]] if finding["category"] == "relationship" else \
            [finding[key] for key in ("sensor", "other") if key in finding]
        sensors = [{"sensor": s, "mechanisms": sorted(supported[s])} for s in pair if s in supported]
        rest = [s for s in pair if s in marked and s not in supported]
        out.append({"a": pair[0], "b": pair[1] if len(pair) > 1 else None, "category": finding["category"],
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
        check = {"moves_with": _check_moves_with, "responds": _check_responds}.get(declared["kind"], _check_beyond)
        finding, short = check(declared, ref_tables, cur, size)
        if "other" in declared:
            edges.append({"a": declared["sensor"], "b": declared["other"], "source": "declared", "kind": declared["kind"],
                          "directed": declared["kind"] != "moves_with", "broken": finding is not None, "checked": short is None})
        findings += [finding] if finding else []
        insufficient += [short] if short else []
    return {"version": VERSION, "sensors": shared, "edges": edges, "findings": findings, "insufficient": insufficient,
            "declared": len(rules), "rules": {"related": RELATED, "broken": BROKEN, "window": size, "max_windows": MAX_WINDOWS,
                      "stable": STABLE, "persist": PERSIST, "min_values": MIN_PAIR_VALUES},
            "statement": "Correlation shows how sensors move together, not which one causes the other."}
