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
from contextlib import closing
import csv
import hashlib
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
# Lag between related sensors: searched within +/- MAX_LAG records on at most LAG_VALUES records of each file; a timing
# shift needs the best lag to move by LAG_MIN records from the references' and to raise |r| by LAG_GAIN over the
# references' lag. Correlation and lag describe how two sensors move together, not which one causes the other.
MAX_LAG, LAG_VALUES, LAG_MIN, LAG_GAIN = 12, 4000, 2, 0.1
CORRECTABLE = ("unit_change", "calibration_offset")


def _number(text):
    """A finite float for a numeric cell (integer or decimal), else None."""
    kind = kind_of(text)
    if kind not in ("integer", "decimal"):
        return None
    return float(text.strip())  # at most 15 digits on each side of the point: always finite


class _Columns(dict):
    """The columns of one file whose numbers are read once, although each sensor is in many pairs."""

    def __init__(self, columns):
        super().__init__(columns)
        self.numbers = {}


def _series(columns, name):
    """The value of every record of a sensor: a float, or None where the cell is not a number."""
    read = getattr(columns, "numbers", {})
    if name not in read:
        read[name] = [_number(v) for v in columns[name]]
    return read[name]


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
    with closing(sqlite3.connect(":memory:")) as connection:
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
    return [(x, y) for x, y in zip(_series(columns, a), _series(columns, b)) if x is not None and y is not None]


def _lagged_r(columns, a, b, lag):
    """Pearson r between ``a`` at record i and ``b`` at record i + ``lag`` (both filled), or None."""
    xs, ys, start = _series(columns, a)[:LAG_VALUES], _series(columns, b)[:LAG_VALUES], max(0, -lag)
    pairs = [(x, y) for x, y in zip(xs[start:], ys[start + lag:]) if x is not None and y is not None]
    return _pearson(pairs) if len(pairs) >= MIN_PAIR_VALUES else None


def _best_lag(columns, a, b):
    """(lag, r) with the largest |r| within +/- ``MAX_LAG`` records (the smaller lag on a tie), or (None, None)."""
    best = (None, None)
    for lag in sorted(range(-MAX_LAG, MAX_LAG + 1), key=abs):
        r = _lagged_r(columns, a, b, lag)
        if r is not None and (best[1] is None or abs(r) > abs(best[1]) + 1e-12):
            best = (lag, r)
    return best


def cross_sensor(references, payload):
    """A21: sensor pairs related in the references (|r| >= 0.5) whose correlation moved by 0.3 or more, and the lag at
    which each pair moves together: a pair whose best lag moved (a clock or sampling shift of one sensor) is reported
    as ``timing_shift``.

    Two sensors that wander on their own can look related by chance. A pair is ``steady`` when it is related in most
    windows of the references (the rule of ``aegisflow_dr.relations``; references shorter than a window are not judged).
    Only a steady pair counts as broken, and a timing shift needs reference files that agree on the lag."""
    from .relations import STABLE, stability  # that module builds on this one
    if not references:
        raise InputRejected("Cross-sensor checks need the reference files")
    header, _, current = _table(payload)
    pooled = {}
    for reference in references:
        ref_header, _, ref_columns = _table(reference)
        for name in ref_header:
            pooled.setdefault(name, []).extend(ref_columns[name])
    current, pooled = _Columns(current), _Columns(pooled)
    per_file = [_Columns(_table(reference)[2]) for reference in references]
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
            share = stability(per_file, a, b)
            steady = share is None or share >= STABLE
            lags = sorted(lag for lag, _ in (_best_lag(cols, a, b) for cols in per_file)
                          if lag is not None)
            ref_lag = lags[len(lags) // 2] if lags else None
            lag, r_lag = _best_lag(current, a, b)
            at_ref = None if ref_lag is None else _lagged_r(current, a, b, ref_lag)
            shifted = (ref_lag is not None and lag is not None and lags[-1] - lags[0] < LAG_MIN and abs(lag - ref_lag) >= LAG_MIN
                       and abs(r_lag) - abs(at_ref or 0.0) >= LAG_GAIN)
            pairs.append({"a": a, "b": b, "reference_r": _round(r_before, 4), "current_r": _round(r_after, 4),
                          "steady": steady, "broken": steady and (r_after is None or moved >= BROKEN), "reference_lag": ref_lag, "current_lag": lag,
                          "current_r_at_lag": _round(r_lag, 4), "current_r_at_reference_lag": _round(at_ref, 4),
                          "timing_shift": shifted})
    return {"sensors": len(shared), "pairs_checked": len(shared) * (len(shared) - 1) // 2, "related_pairs": pairs,
            "broken": [[p["a"], p["b"]] for p in pairs if p["broken"]],
            "unsteady": [[p["a"], p["b"]] for p in pairs if not p["steady"]],
            "timing_shifts": [[p["a"], p["b"]] for p in pairs if p["timing_shift"]], "rule": "abs_r_0.5_moved_0.3",
            "lag_rule": {"max_lag": MAX_LAG, "values": LAG_VALUES, "min_lag_change": LAG_MIN, "min_r_gain": LAG_GAIN}}


def _change_of(segments, column):
    """(A20's split of ``column`` or None, reason it does not allow a correction or None). ``segments`` is the record of
    ``aegisflow_dr.segments.describe``; None means A20 gave no change point evidence."""
    if segments is None:
        return None, "no_change_point_evidence"
    item = next((c for c in segments["columns"] if c["column"] == column), None)
    if item is None:
        return None, "no_change_point_evidence"
    change = item["change"]
    if change is None or change["evidence"] == "insufficient":
        return None, None  # no change inside the file: the whole column may have changed (checked by quarters)
    if change["evidence"] != "strong":
        return None, "change_point_uncertain"
    if change["shape"] != "step" or not change.get("flat_sides"):
        return None, "gradual_change"
    return change, None


def _whole_file(segments, column, mechanism, old, new):
    """Whether every quarter of the file shows the same change from the reference mean ``old`` as the whole file
    (``new``): within half to one and a half times the shift, or the same power of ten for a unit change. A drift or an
    offset that starts later fails, and goes to a person."""
    item = next((c for c in segments["columns"] if c["column"] == column), None)
    quarters = (item or {}).get("quarter_means") or []
    if len(quarters) != 4 or any(q is None for q in quarters):
        return False
    if mechanism == "unit_change":
        def power(x):
            return round(math.log10(x / old)) if x and old and x / old > 0 else None
        return len({power(q) for q in quarters} | {power(new)}) == 1
    shift = new - old
    return bool(shift) and all(0.5 <= (q - old) / shift <= 1.5 for q in quarters)


def corrections(investigation, baseline, profile, segments=None, together=()):
    """A30: one correction per supported unit change or calibration offset; others need a person.

    The correction rests on A20's change point evidence (``segments``):

    * no change inside the file and every quarter of it shifted alike (``quarter_means``): the whole column is
      corrected (``from_record`` 1) by the difference (or the power of ten) between its mean and the reference mean;
      when the quarters disagree (a drift, or an offset that starts where A20 could not see it) a person decides;
    * a strong step at record k with flat sides (``flat_sides``: neither side drifts by more than a quarter of the
      step): only records from k on are corrected, by the difference (or power of ten) between the
      levels after and before the step in the file itself; the records before k keep their values;
    * a gradual change, a change that is not strong (uncertain, within the references' own range, unchecked) or no
      evidence at all: no correction, the item goes to a person with that reason;
    * a sensor in ``together``, whose twin (``aegisflow_dr.twin``, A21) says it still reads what the other sensors lead
      one to expect: they moved together, which looks like the process. Correcting it would break a healthy sensor, so
      a person decides.

    A correction is a proposal: A31 tries it on a copy and a person approves it (A33); nothing is applied to the file."""
    means = {c["name"]: c.get("mean") for c in profile["columns"]}
    out, manual = [], []
    for hypothesis in investigation["hypotheses"]:
        if hypothesis["status"] != "supported":
            continue
        column, mechanism = hypothesis["column"], hypothesis["mechanism"]
        before, now = baseline["numeric"].get(column, {}).get("mean"), means.get(column)
        if mechanism not in CORRECTABLE or before in (None, 0) or now in (None, 0):
            manual.append({"column": column, "mechanism": mechanism, "reason": "not_correctable"})
            continue
        if column in together:
            manual.append({"column": column, "mechanism": mechanism, "reason": "moved_together"})
            continue
        change, reason = _change_of(segments, column)
        if reason:
            manual.append({"column": column, "mechanism": mechanism, "reason": reason})
            continue
        start, old, new = (change["record"], change["before"]["mean"], change["after"]["mean"]) if change else (1, before, now)
        if not change and not _whole_file(segments, column, mechanism, before, now):
            manual.append({"column": column, "mechanism": mechanism, "reason": "not_whole_file"})
            continue
        if mechanism == "unit_change":
            power = round(math.log10(abs(new / old))) if old and new and new / old > 0 else 0
            if power == 0:
                manual.append({"column": column, "mechanism": mechanism, "reason": "no_power_of_ten"})
            else:
                out.append({"column": column, "mechanism": mechanism, "operation": "divide", "value": 10.0 ** power,
                            "from_record": start})
        else:
            out.append({"column": column, "mechanism": mechanism, "operation": "subtract", "value": _round(new - old),
                        "from_record": start})
    return {"corrections": out, "manual": manual}


def _apply(payload, items):
    header, rows, _ = _table(payload)
    position = {name: i for i, name in enumerate(header)}
    fixed = [list(row) for row in rows]
    for item in items:
        j = position[item["column"]]
        for row in fixed[item.get("from_record", 1) - 1:]:
            number = _number(row[j])
            if number is not None:
                value = number / item["value"] if item["operation"] == "divide" else number - item["value"]
                row[j] = repr(round(value, 9))
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(fixed)
    return out.getvalue().encode("utf-8")


def _column_stats(rows, j, first):
    values = [v for v in (_number(r[j]) for r in rows[first:]) if v is not None]
    if not values:
        return None
    ordered = sorted(values)
    mid = len(ordered) // 2
    middle = ordered[mid] if len(ordered) % 2 else (ordered[mid - 1] + ordered[mid]) / 2
    mean = math.fsum(values) / len(values)
    sd = math.sqrt(math.fsum((v - mean) ** 2 for v in values) / len(values))
    return {"count": len(values), "mean": _round(mean), "sd": _round(sd), "median": _round(middle)}


def corrected_copy(payload, items, baseline=None):
    """A person approved ``items`` (A30 proposals): their corrected copy as bytes, and a report of what changed.

    The copy is new bytes; ``payload`` is not modified (its SHA-256 is read before and after). Per item the report
    gives the corrected column's mean, standard deviation and median before and after, over the corrected records
    and over the whole column, with the difference from the reference mean when a baseline is given; and it checks
    that every other column and every record before ``from_record`` is identical in the copy."""
    if not items:
        raise InputRejected("There is no approved correction")
    digest = hashlib.sha256(payload).hexdigest()
    copy = _apply(payload, items)
    header, rows, _ = _table(payload)
    _, fixed, _ = _table(copy)
    position = {name: i for i, name in enumerate(header)}
    touched = {position[item["column"]] for item in items}
    report = []
    for item in items:
        j, first = position[item["column"]], item.get("from_record", 1) - 1
        reference = (baseline or {}).get("numeric", {}).get(item["column"], {}).get("mean")
        entry = {"column": item["column"], "operation": item["operation"], "value": item["value"],
                 "from_record": first + 1, "records_changed": sum(1 for r in rows[first:] if _number(r[j]) is not None)}
        for name, start in (("corrected_part", first), ("whole_column", 0)):
            before, after = _column_stats(rows, j, start), _column_stats(fixed, j, start)
            if reference is not None:
                for stats in (before, after):
                    if stats:
                        stats["mean_minus_reference"] = _round(stats["mean"] - reference)
            entry[name] = {"before": before, "after": after}
        entry["records_before_unchanged"] = all(a[j] == b[j] for a, b in zip(rows[:first], fixed[:first]))
        report.append(entry)
    others = all([v for k, v in enumerate(a) if k not in touched] == [v for k, v in enumerate(b) if k not in touched]
                 for a, b in zip(rows, fixed)) and len(rows) == len(fixed)
    return copy, {"corrections": report, "other_columns_unchanged": others, "original_sha256": digest,
                  "copy_sha256": hashlib.sha256(copy).hexdigest(),
                  "original_changed": hashlib.sha256(payload).hexdigest() != digest}


def _keys(findings):
    return sorted({(f["check"], f["column"] or "") for f in findings})


def sandbox(baseline, payload, items, as_of=None):
    """A31: apply the corrections to a copy in memory and compare that copy with the baseline again."""
    if not items:
        raise InputRejected("There is no correction to try")
    digest = hashlib.sha256(payload).hexdigest()
    before = compare(baseline, payload, as_of=as_of)["findings"]
    copy = _apply(payload, items)
    after = compare(baseline, copy, as_of=as_of)["findings"]
    corrected = {item["column"] for item in items}
    return {"corrections": len(items), "before": [list(k) for k in _keys(before)], "after": [list(k) for k in _keys(after)],
            "cleared": sorted(c for c in corrected if not any(f["column"] == c for f in after)),
            "still_flagged": sorted(c for c in corrected if any(f["column"] == c for f in after)),
            "original_sha256": digest, "copy_sha256": hashlib.sha256(copy).hexdigest(),
            "original_changed": hashlib.sha256(payload).hexdigest() != digest}


def regression(trial, profile):
    """A32: findings the corrected copy has that the original had not, and the records a re-delivery would cover."""
    before = {tuple(k) for k in trial["before"]}
    new = [list(k) for k in trial["after"] if tuple(k) not in before]
    filled = {c["name"]: c["filled"] for c in profile["columns"]}
    backfill = sum(filled.get(column, 0) for column in trial["cleared"] + trial["still_flagged"])
    return {"new_findings": new, "passed": not new and not trial["still_flagged"], "backfill_records": backfill}
