# SPDX-License-Identifier: Apache-2.0
"""Measurement of the sensor relation checks on generated files where only a relation changes.

Each *group* is one generated process: ``temp_c`` is a wave (period 60 to 140 records) plus Gaussian noise,
``pressure_kpa`` follows temp (100 + 0.8 * (temp - 20) plus a little noise) and ``flow_lpm`` is unrelated noise. The
reference file and every variant of a group come from the same process with different noise. The variants:

- ``clean``: a new file of the same process (any finding is a false alarm);
- ``decouple_all`` / ``decouple_late``: from record 1, or from a record between 101 and 300, pressure follows another
  temperature path: the same wave height and noise, a period DRIFT_PERIOD times longer and a random phase, so the two
  waves drift in and out of step. Each sensor keeps the same range and spread, so a check of one sensor at a time has
  little to see; only the relation between the two changes. (A first version used the same period with a random phase;
  a small phase difference then keeps the relation, so the expected answer was not clear. It was replaced after a
  five-group trial, before the measurement; no threshold was changed.)
- ``lag_3`` / ``lag_8`` / ``lag_20``: pressure follows temp 3, 8 or 20 records late (a clock shift of one sensor).

Four detectors run on every file: the per-sensor layers (the reference comparison, the in-file checks and the change
points on temp or pressure, as in the layer benchmark), A21's whole-file rule (\\|r\\| moved by 0.3), its lag search
(``timing_shift``), and the window relations of ``aegisflow_dr.relations``. All thresholds were fixed in their modules
before this measurement and are not tuned here.

Scope, stated plainly: generated series only, fault kinds chosen by the authors, no real sensors. Rates carry their
counts and a Wilson 95% interval. Run: ``python -m aegisflow_dr.relations_eval [--groups N] [--seed S] [--json]``.
"""
import argparse
import datetime as dt
import json
import math
from random import Random

from . import relations, segments, sensor_team
from .baseline import build_baseline, compare
from .check_evaluation import wilson
from .profiling import profile_csv

VERSION = "1"
GROUPS, RECORDS, SEED = 40, 400, 20261228
VARIANTS = ("clean", "decouple_all", "decouple_late", "lag_3", "lag_8", "lag_20")
FAULTY = VARIANTS[1:]
DETECTORS = ("per_sensor", "whole_file", "timing_shift", "windows")
PAIR = ("temp_c", "pressure_kpa")
DRIFT_PERIOD = 1.618
START = dt.datetime(2026, 1, 1)


def _temp_path(rng, period, records, phase):
    return [20 + 2 * math.sin(2 * math.pi * (i + phase) / period) + rng.gauss(0, 0.3) for i in range(records)]


def series(group, variant, seed=SEED, file=1):
    """(rows as lists of text, the first changed record or None) of one generated file."""
    rng = Random("%d-%d-%s-%d" % (seed, group, variant, file))
    period = Random("%d-%d" % (seed, group)).uniform(60, 140)
    lag = int(variant.split("_")[1]) if variant.startswith("lag_") else 0
    temp = _temp_path(rng, period, RECORDS + lag, rng.uniform(0, period))
    follows = temp[:RECORDS]
    start = None
    if variant.startswith("decouple"):
        start = 0 if variant == "decouple_all" else rng.randint(100, 299)
        other = _temp_path(rng, period * DRIFT_PERIOD, RECORDS, rng.uniform(0, period))
        follows = temp[:start] + other[start:RECORDS]
    if lag:
        temp, follows, start = temp[lag:], temp[:RECORDS], 0
    rows = []
    for i in range(RECORDS):
        stamp = (START + dt.timedelta(minutes=i + file * RECORDS)).isoformat()
        rows.append([stamp, "%.3f" % temp[i], "%.3f" % (100 + 0.8 * (follows[i] - 20) + rng.gauss(0, 0.1)),
                     "%.3f" % (5 + rng.gauss(0, 0.5))])
    return rows, start


def csv_bytes(rows):
    return ("\n".join(["ts,temp_c,pressure_kpa,flow_lpm"] + [",".join(r) for r in rows]) + "\n").encode()


def detect(reference, current):
    """Which detectors flag the temp-pressure relation, and the first record the window check names."""
    base = build_baseline([reference])
    sensors = set(PAIR)
    per_sensor = (any(f["column"] in sensors for f in compare(base, current)["findings"])
                  or any(f["column"] in sensors for f in profile_csv(current)["findings"])
                  or any(c in sensors for c, _ in segments.flagged(segments.describe(base, current, [reference]))))
    a21 = sensor_team.cross_sensor([reference], current)
    rel = relations.describe([reference], current)
    found = [f for f in rel["findings"] if (f["a"], f["b"]) == PAIR]
    first = found[0]["intervals"][0]["first_record"] if found else None
    return {"per_sensor": per_sensor, "whole_file": list(PAIR) in a21["broken"],
            "timing_shift": list(PAIR) in a21["timing_shifts"], "windows": bool(found),
            "any_other": any((f["a"], f["b"]) != PAIR for f in rel["findings"])}, first


def run(groups=GROUPS, seed=SEED):
    cases = []
    for group in range(groups):
        reference = csv_bytes(series(group, "clean", seed, file=0)[0])
        for variant in VARIANTS:
            rows, start = series(group, variant, seed)
            flags, first = detect(reference, csv_bytes(rows))
            cases.append({"group": group, "variant": variant, "start_record": None if start is None else start + 1,
                          "flags": flags, "first_record": first})
    return cases


def _rate(hits, n):
    return {"hits": hits, "n": n, "rate": round(hits / n, 4) if n else None, "ci95": wilson(hits, n)}


def _quantile(values, q):
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(q * len(ordered)))] if ordered else None


def summarise(cases, seed=SEED):
    by_variant = {}
    for variant in VARIANTS:
        rows = [c for c in cases if c["variant"] == variant]
        by_variant[variant] = {d: _rate(sum(c["flags"][d] for c in rows), len(rows)) for d in DETECTORS}
    faulty = [c for c in cases if c["variant"] in FAULTY]
    clean = [c for c in cases if c["variant"] == "clean"]
    late = [c for c in cases if c["variant"] == "decouple_late" and c["first_record"] is not None]
    errors = [c["first_record"] - c["start_record"] for c in late]
    return {"version": VERSION, "seed": seed, "groups": len(clean), "records": RECORDS, "by_variant": by_variant,
            "false_alarms": {d: _rate(sum(c["flags"][d] for c in clean), len(clean)) for d in DETECTORS},
            "unrelated_pair_findings": sum(c["flags"]["any_other"] for c in cases),
            "only_windows": sum(c["flags"]["windows"] and not any(c["flags"][d] for d in DETECTORS[:3]) for c in faulty),
            "windows_not_whole_file": sum(c["flags"]["windows"] and not c["flags"]["whole_file"] for c in faulty),
            "whole_file_not_windows": sum(c["flags"]["whole_file"] and not c["flags"]["windows"] for c in faulty),
            "any_detector": _rate(sum(any(c["flags"][d] for d in DETECTORS) for c in faulty), len(faulty)),
            "any_without_windows": _rate(sum(any(c["flags"][d] for d in DETECTORS[:3]) for c in faulty), len(faulty)),
            "start_error": {"cases": len(errors), "median": _quantile(errors, 0.5), "p95": _quantile([abs(e) for e in errors], 0.95),
                            "earliest": min(errors) if errors else None, "latest": max(errors) if errors else None}}


def markdown(summary):
    names = {"per_sensor": "Per-sensor layers", "whole_file": "A21 whole file", "timing_shift": "A21 lag search",
             "windows": "Window relations"}
    lines = ["| Variant | " + " | ".join(names[d] for d in DETECTORS) + " |", "|---|" + "---|" * len(DETECTORS)]
    for variant in VARIANTS:
        cells = []
        for d in DETECTORS:
            r = summary["by_variant"][variant][d]
            cells.append("%d/%d [%.0f–%.0f%%]" % (r["hits"], r["n"], 100 * r["ci95"][0], 100 * r["ci95"][1]))
        lines.append("| %s | %s |" % (variant, " | ".join(cells)))
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--groups", type=int, default=GROUPS)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    summary = summarise(run(args.groups, args.seed), args.seed)
    print(json.dumps(summary, indent=1) if args.json else markdown(summary))
    return summary


if __name__ == "__main__":  # pragma: no cover
    main()
