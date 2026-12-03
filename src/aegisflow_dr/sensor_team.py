# SPDX-License-Identifier: Apache-2.0
"""Sensor-file duties for the catalog roles whose original duties assume order extracts, logs or CDC streams.

In a sensor analysis (an agent run with ``team="sensor"``) these roles do the matching work on the new sensor file,
its saved baseline and, where given, the reference files themselves:

- A07 ``acquisition``: the recording run of the file (first and last time, span, median and longest interval).
- A09 ``contract``: the data contract the baseline implies (columns, roles, a plausible range per numeric sensor).
- A12 ``error_markers``: logger error codes in the values: sentinel numbers (-9999, 32767, ...) and error words.
- A13 ``impact``: which sensors the findings touch and what share of their records.
- A14 ``sql_crosscheck``: the per-sensor count, minimum, maximum and mean recomputed in SQL (in-memory SQLite) and
  compared with the profiler's figures.
- A16 ``replay``: records whose time falls inside a reference file's time window (data delivered again).
- A17 ``types``: each column's role against the baseline, and the share of numeric values per numeric sensor.
- A18 ``time_keys``: records per timestamp and records with an empty sensor value.
- A19 ``completeness``: records expected from the span and the baseline's sampling interval against records present.
- A21 ``cross_sensor``: the correlation of each related sensor pair in the references against the new file.
- A30 ``corrections``: a correction for each supported unit change (divide by a power of ten) or calibration offset
  (subtract the mean difference); other mechanisms get none.
- A31 ``sandbox``: the corrections applied to a copy of the file in memory and the comparison run again.
- A32 ``regression``: whether the corrected copy cleared the corrected sensors' findings without new ones elsewhere.

Everything is deterministic and bounded by the table reader's limits; nothing is written back to any file. The
corrections are proposals for a person: the copy is never saved and the original file is never changed.
"""
import csv
import io
import math
import sqlite3
from statistics import median

from .baseline import compare
from .pipeline import InputRejected
from .profiling import kind_of, parse_timestamp, read_table

SENTINELS = frozenset({-99999.0, -9999.0, -999.0, 9999.0, 99999.0, 32767.0, -32768.0, 65535.0, 2147483647.0})
ERROR_WORDS = frozenset({"err", "error", "fault", "fail", "failed", "nan", "n/a", "#n/a", "na", "null", "none", "inf",
                         "-inf", "overflow", "underflow", "---", "bad", "invalid", "#value!", "#div/0!", "#ref!",
                         "timeout", "offline"})
RANGE_SD, MIN_PAIR_VALUES, RELATED, BROKEN, MAX_SENSORS, LISTED = 6.0, 30, 0.5, 0.3, 12, 20
CORRECTABLE = ("unit_change", "calibration_offset")


def _number(text):
    """A finite float for a numeric cell (integer or decimal), else None."""
    kind = kind_of(text)
    if kind not in ("integer", "decimal"):
        return None
    return float(text.strip())  # at most 15 digits on each side of the point: always finite


def _table(payload):
    header, rows = read_table(payload)
    return header, rows, {name: [row[i] for row in rows] for i, name in enumerate(header)}


def _numeric_columns(header, columns):
    """Columns where at least 90% of the filled cells are numbers (the profiler's numeric role rule)."""
    out = []
    for name in header:
        filled = [v for v in columns[name] if v.strip()]
        if filled and sum(_number(v) is not None for v in filled) >= 0.9 * len(filled):
            out.append(name)
    return out


def _times(values):
    return [parse_timestamp(v.strip()) for v in values]


def _round(value, digits=6):
    return None if value is None else round(value, digits)


def acquisition(payload, time_column):
    """A07: the file's recording run, read from its time column."""
    if time_column is None:
        raise InputRejected("The file has no time column")
    _, rows, columns = _table(payload)
    stamps = [t for t in _times(columns[time_column]) if t is not None]
    if len(stamps) < 2:
        raise InputRejected("The time column needs at least two readable times")
    try:
        ordered = sorted(stamps)
    except TypeError as error:  # mixed time zones cannot be ordered
        raise InputRejected("The time column mixes times with and without a time zone") from error
    gaps = [(b - a).total_seconds() for a, b in zip(ordered, ordered[1:])]
    return {"records": len(rows), "timed": len(stamps), "first": ordered[0].isoformat(), "last": ordered[-1].isoformat(),
            "span_seconds": _round((ordered[-1] - ordered[0]).total_seconds(), 3),
            "median_interval_seconds": _round(median(gaps), 3), "longest_interval_seconds": _round(max(gaps), 3)}


def contract(baseline, payload):
    """A09: the baseline's implied contract and the new file's breaches of it."""
    header, _, columns = _table(payload)
    expected = [c["name"] for c in baseline["columns"]]
    sensors = []
    for name, stats in sorted(baseline["numeric"].items()):
        if name not in columns or stats.get("sd") is None:
            continue
        low, high = stats["mean"] - RANGE_SD * stats["sd"], stats["mean"] + RANGE_SD * stats["sd"]
        numbers = [(i, _number(v)) for i, v in enumerate(columns[name], 1)]
        outside = [i for i, x in numbers if x is not None and not low <= x <= high]
        sensors.append({"column": name, "low": _round(low), "high": _round(high),
                        "checked": sum(x is not None for _, x in numbers), "outside": len(outside),
                        "records": outside[:LISTED]})
    return {"range_rule": "mean_plus_minus_6_sd", "missing": [n for n in expected if n not in columns],
            "unexpected": [n for n in header if n not in expected], "sensors": sensors,
            "breaches": sum(s["outside"] for s in sensors)}


def error_markers(payload):
    """A12: sentinel numbers and error words, per column, with the first records where they occur."""
    header, _, columns = _table(payload)
    found = []
    for name in header:
        sentinel, words = [], []
        for i, value in enumerate(columns[name], 1):
            text = value.strip()
            number = _number(text)
            if number is not None and number in SENTINELS:
                sentinel.append(i)
            elif text and text.lower() in ERROR_WORDS:
                words.append(i)
        if sentinel or words:
            found.append({"column": name, "sentinels": len(sentinel), "error_words": len(words),
                          "records": sorted(sentinel + words)[:LISTED]})
    return {"columns": found, "markers": sum(c["sentinels"] + c["error_words"] for c in found)}


def impact(observations, profile):
    """A13: the sensors the findings touch, and the share of each one's records the profiler flagged."""
    records = max(profile["records"], 1)
    touched = {}
    for o in observations:
        if o["column"] is not None:
            touched.setdefault(o["column"], {"column": o["column"], "checks": set(), "flagged": 0})["checks"].add(o["check"])
    for finding in profile["findings"]:
        if finding["column"] in touched:
            touched[finding["column"]]["flagged"] = max(touched[finding["column"]]["flagged"], finding["count"])
    sensors = [{"column": s["column"], "checks": sorted(s["checks"]), "flagged": s["flagged"],
                "share": _round(s["flagged"] / records, 4)} for s in sorted(touched.values(), key=lambda s: s["column"])]
    whole = sorted({o["check"] for o in observations if o["column"] is None})
    return {"sensors": sensors, "file_level": whole, "records": profile["records"]}


def sql_crosscheck(payload, profile):
    """A14: count, min, max and mean per numeric sensor recomputed in SQL and compared with the profiler."""
    header, rows, columns = _table(payload)
    numeric = [c for c in profile["columns"] if c["role"] == "numeric"]
    out = []
    with sqlite3.connect(":memory:") as connection:
        names = ["c%d" % i for i in range(len(numeric))]  # positional names: no column name reaches the SQL text
        connection.execute("CREATE TABLE readings (%s)" % ", ".join(n + " REAL" for n in names) if names else
                           "CREATE TABLE readings (c0 REAL)")
        if names:
            values = [[_number(v) for v in columns[c["name"]]] for c in numeric]
            connection.executemany("INSERT INTO readings VALUES (%s)" % ", ".join("?" * len(names)), list(zip(*values)))
        for name, column in zip(names, numeric):
            count, low, high, mean = connection.execute(
                "SELECT COUNT(%s), MIN(%s), MAX(%s), AVG(%s) FROM readings" % (name, name, name, name)).fetchone()
            agrees = count > 0 and all(math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-9) for a, b in (
                (low, column["min"]), (high, column["max"]), (mean, column["mean"])))
            out.append({"column": column["name"], "count": count, "min": low, "max": high,
                        "mean": _round(mean), "agrees": bool(agrees)})
    return {"engine": "sqlite_in_memory", "rows": len(rows), "sensors": out,
            "disagreements": [s["column"] for s in out if not s["agrees"]]}


def replay(baseline, payload, time_column):
    """A16: records whose time falls inside a reference file's own time window (data delivered again)."""
    if time_column is None:
        raise InputRejected("The file has no time column")
    _, _, columns = _table(payload)
    windows = []
    for reference in baseline["references"]:
        first, last = parse_timestamp(str(reference.get("first") or "")), parse_timestamp(str(reference.get("last") or ""))
        if first is not None and last is not None:
            windows.append((first, last))
    inside, comparable = [], 0
    for i, stamp in enumerate(_times(columns[time_column]), 1):
        if stamp is None:
            continue
        for first, last in windows:
            try:
                hit = first <= stamp <= last
            except TypeError:  # one side has a time zone and the other not: not comparable
                continue
            comparable += 1
            if hit:
                inside.append(i)
                break
    return {"reference_windows": len(windows), "compared": comparable, "replayed": len(inside),
            "records": inside[:LISTED]}


def types(baseline, profile):
    """A17: each column's role now against the baseline, with the numeric share of each numeric sensor."""
    before = {c["name"]: c["role"] for c in baseline["columns"]}
    changed, shares = [], []
    for column in profile["columns"]:
        if column["name"] in before and before[column["name"]] != column["role"]:
            changed.append({"column": column["name"], "baseline": before[column["name"]], "current": column["role"]})
    for finding in profile["findings"]:
        if finding["check"] == "type_mismatch":
            shares.append({"column": finding["column"], "non_numeric": finding["count"]})
    return {"role_changes": changed, "type_mismatches": shares, "compared": len(before)}


def time_keys(payload, time_column):
    """A18: how many records share a timestamp, and records with an empty sensor value."""
    if time_column is None:
        raise InputRejected("The file has no time column")
    header, rows, columns = _table(payload)
    counts = {}
    for value in columns[time_column]:
        counts[value.strip()] = counts.get(value.strip(), 0) + 1
    shared = {k: n for k, n in counts.items() if n > 1}
    index = header.index(time_column)
    incomplete = [i for i, row in enumerate(rows, 1) if any(not v.strip() for j, v in enumerate(row) if j != index)]
    return {"timestamps": len(counts), "shared_timestamps": len(shared), "max_per_timestamp": max(counts.values()),
            "incomplete_records": len(incomplete), "records": incomplete[:LISTED]}


def completeness(baseline, payload, time_column):
    """A19: records expected from the time span and the baseline's sampling interval, against records present."""
    run = acquisition(payload, time_column)
    interval = baseline["sampling"].get("median_interval_seconds")
    if not interval:
        raise InputRejected("The baseline has no sampling interval")
    expected = int(round(run["span_seconds"] / interval)) + 1
    present = run["timed"]
    return {"interval_seconds": interval, "expected": expected, "present": present,
            "missing": max(0, expected - present), "surplus": max(0, present - expected),
            "ratio": _round(present / expected, 4)}


def _pearson(pairs):
    n = len(pairs)
    mx, my = sum(x for x, _ in pairs) / n, sum(y for _, y in pairs) / n
    sxx = sum((x - mx) ** 2 for x, _ in pairs)
    syy = sum((y - my) ** 2 for _, y in pairs)
    if sxx == 0 or syy == 0:
        return None
    return sum((x - mx) * (y - my) for x, y in pairs) / math.sqrt(sxx * syy)


def _pairs(columns, a, b):
    return [(x, y) for x, y in ((_number(u), _number(v)) for u, v in zip(columns[a], columns[b]))
            if x is not None and y is not None]


def cross_sensor(references, payload):
    """A21: sensor pairs related in the references (|r| >= 0.5) whose correlation moved by 0.3 or more."""
    if not references:
        raise InputRejected("Cross-sensor checks need the reference files")
    header, _, current = _table(payload)
    pooled = {}
    for reference in references:
        ref_header, _, ref_columns = _table(reference)
        for name in ref_header:
            pooled.setdefault(name, []).extend(ref_columns[name])
    lengths = {len(values) for values in pooled.values()}
    if len(lengths) != 1:
        raise InputRejected("The reference files do not share the same columns")
    shared = [n for n in _numeric_columns(header, current) if n in pooled][:MAX_SENSORS]
    pairs = []
    for i, a in enumerate(shared):
        for b in shared[i + 1:]:
            before, after = _pairs(pooled, a, b), _pairs(current, a, b)
            if len(before) < MIN_PAIR_VALUES or len(after) < MIN_PAIR_VALUES:
                continue
            r_before, r_after = _pearson(before), _pearson(after)
            if r_before is None or abs(r_before) < RELATED:
                continue
            moved = None if r_after is None else abs(r_after - r_before)
            pairs.append({"a": a, "b": b, "reference_r": _round(r_before, 4), "current_r": _round(r_after, 4),
                          "broken": r_after is None or moved >= BROKEN})
    return {"sensors": len(shared), "pairs_checked": len(shared) * (len(shared) - 1) // 2, "related_pairs": pairs,
            "broken": [[p["a"], p["b"]] for p in pairs if p["broken"]], "rule": "abs_r_0.5_moved_0.3"}


def corrections(investigation, baseline, profile):
    """A30: one correction per supported unit change or calibration offset; others need a person."""
    means = {c["name"]: c.get("mean") for c in profile["columns"]}
    out, manual = [], []
    for hypothesis in investigation["hypotheses"]:
        if hypothesis["status"] != "supported":
            continue
        column, mechanism = hypothesis["column"], hypothesis["mechanism"]
        before, now = baseline["numeric"].get(column, {}).get("mean"), means.get(column)
        if mechanism not in CORRECTABLE or before in (None, 0) or now in (None, 0):
            manual.append({"column": column, "mechanism": mechanism})
        elif mechanism == "unit_change":
            power = round(math.log10(abs(now / before)))
            if power == 0:
                manual.append({"column": column, "mechanism": mechanism})
            else:
                out.append({"column": column, "mechanism": mechanism, "operation": "divide", "value": 10.0 ** power})
        else:
            out.append({"column": column, "mechanism": mechanism, "operation": "subtract", "value": _round(now - before)})
    return {"corrections": out, "manual": manual}


def _apply(payload, items):
    header, rows, _ = _table(payload)
    position = {name: i for i, name in enumerate(header)}
    fixed = [list(row) for row in rows]
    for item in items:
        j = position[item["column"]]
        for row in fixed:
            number = _number(row[j])
            if number is not None:
                value = number / item["value"] if item["operation"] == "divide" else number - item["value"]
                row[j] = repr(round(value, 9))
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(fixed)
    return out.getvalue().encode("utf-8")


def _keys(findings):
    return sorted({(f["check"], f["column"] or "") for f in findings})


def sandbox(baseline, payload, items, as_of=None):
    """A31: apply the corrections to a copy in memory and compare that copy with the baseline again."""
    if not items:
        raise InputRejected("There is no correction to try")
    before = compare(baseline, payload, as_of=as_of)["findings"]
    after = compare(baseline, _apply(payload, items), as_of=as_of)["findings"]
    corrected = {item["column"] for item in items}
    return {"corrections": len(items), "before": [list(k) for k in _keys(before)], "after": [list(k) for k in _keys(after)],
            "cleared": sorted(c for c in corrected if not any(f["column"] == c for f in after)),
            "still_flagged": sorted(c for c in corrected if any(f["column"] == c for f in after))}


def regression(trial, profile):
    """A32: findings the corrected copy has that the original had not, and the records a re-delivery would cover."""
    before = {tuple(k) for k in trial["before"]}
    new = [list(k) for k in trial["after"] if tuple(k) not in before]
    filled = {c["name"]: c["filled"] for c in profile["columns"]}
    backfill = sum(filled.get(column, 0) for column in trial["cleared"] + trial["still_flagged"])
    return {"new_findings": new, "passed": not new and not trial["still_flagged"], "backfill_records": backfill}
