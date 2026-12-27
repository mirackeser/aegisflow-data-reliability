# SPDX-License-Identifier: Apache-2.0
"""Labelled faults of a real test bench: SKAB (Skoltech Anomaly Benchmark, github.com/waico/SKAB, GPL-3.0), downloaded by
the user and never committed.

A pump moves water round a loop; eight sensors are read once a second. In each run something is done to the loop (a valve
is closed, the rotor is unbalanced, water leaks, ...) and the records are labelled. These are faults of the *process*, not
of a sensor.

**same**: the run is its own reference. Fixed after looking at the labels only, before any method was run.

* Reference: records 1-400 of the run, as in SKAB's own protocol, as two files of 200.
* Healthy window: the up to 200 records right before the labelled start, after record 400. At least 150, the system's
  own minimum for a distribution.
* Fault window: 200 records from 50 before the labelled start on.

**other**: healthy files of other runs are the reference, as the product is meant to be used. Added after the first plan
had been measured, and tried on the 16 valve1 runs first; no rule of the product was changed for it.

* References: the healthy beginnings of the five runs nearest in time.
* Healthy window: the healthy beginning of this run. Fault window: as many records, from record 201 on, so that it ends
  200 records after the labelled start.

``beyond`` is ``full`` without the sensors whose only distance is within the references' own variation
(``aegisflow_dr.variation``; it needs three references, so in **same** it equals ``full``). A run whose labelled start is inside the first 400 records is left out. Methods and rules are those of
``aegisflow_dr.methods_eval``: a method *flags* a window when it names a sensor (or, for the two methods without sensors,
the file). *New* means that it names something it does not name in the healthy window of the same run. The start is the
strongest change point of a sensor. The labels name no sensor, so which sensor is right is not scored.

    PYTHONPATH=src python3 tools/real_data_skab.py <SKAB data folder> [--jobs N] > skab.json
"""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import csv
import io
import json
from pathlib import Path
from statistics import median

from aegisflow_dr import methods_eval as me, variation
from aegisflow_dr.baseline import MIN_VALUES, build_baseline, compare
from aegisflow_dr.check_evaluation import wilson
from aegisflow_dr.profiling import profile_csv, read_table
from aegisflow_dr.tabular import normalize

TRAIN, REFERENCE, WINDOW, BEFORE, NEAR, OTHERS = 400, 200, 200, 50, 30, 5
METHODS = me.METHODS + ("beyond",)
PLANS = ("same", "other")
LABELS = ("anomaly", "changepoint")


def load(payload):
    """(header without the labels, rows, the zero-based first labelled record or None), read by the product's own reader."""
    header, rows = read_table(normalize(payload)["csv"])
    keep = [i for i, name in enumerate(header) if name not in LABELS]
    mark = header.index("anomaly")
    start = next((i for i, row in enumerate(rows) if float(row[mark]) > 0), None)
    return [header[i] for i in keep], [[row[i] for i in keep] for row in rows], start


def table(header, rows):
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows([header] + rows)
    return out.getvalue().encode()


def columns(header, rows):
    return {name: [float(row[i]) for row in rows] for i, name in enumerate(header) if i}


def same(rows, start):
    """(reference blocks, healthy window or None, fault window, the place of the labelled start in it)."""
    healthy = rows[max(TRAIN, start - WINDOW):start]
    return ([rows[i:i + REFERENCE] for i in range(0, TRAIN, REFERENCE)], healthy if len(healthy) >= MIN_VALUES else None,
            rows[start - BEFORE:start - BEFORE + WINDOW], BEFORE)


def other(runs, k):
    """The same for run ``k`` of ``runs`` ([(rows, start)] in order of time) against its neighbours in time."""
    near = sorted((i for i in range(len(runs)) if i != k), key=lambda i: abs(i - k))[:OTHERS]
    rows, start = runs[k]
    return [runs[i][0][:runs[i][1]] for i in near], rows[:start], rows[WINDOW:WINDOW + start], start - WINDOW


def judge(header, blocks, window, judges):
    """({method: [names]}, the record of the strongest change point or None) for one window."""
    payloads, payload = [table(header, b) for b in blocks], table(header, window)
    usual = {(f["check"], f["column"]) for p in payloads for f in profile_csv(p)["findings"]}
    base = build_baseline(payloads)
    said, evidence, _ = me.layers(payloads, base, usual, payload)
    said.update({m: r.judge(columns(header, window)) for m, r in judges.items()})
    within = {i["column"] for i in variation.describe(payloads, compare(base, payload))["items"] if i["status"] == "within_references"}
    said["beyond"] = [s for s in said["full"] if s not in within]
    strong = [c["change"] for c in evidence["segments"]["columns"] if c["change"] and c["change"]["evidence"] == "strong"]
    best = max(strong, key=lambda c: c["statistic"], default=None)
    return {m: sorted(names) for m, names in said.items()}, best and best["record"]


def one(item):
    """What every method says about one run under one plan."""
    name, plan, header, (blocks, healthy, fault, begin) = item
    judges = {m: me.Records(m, [columns(header, b) for b in blocks]) for m in me.RECORD_METHODS}
    said, change = judge(header, blocks, fault, judges)
    return {"run": name, "plan": plan, "fault": said, "off": None if change is None else abs(change - begin - 1),
            "healthy": judge(header, blocks, healthy, judges)[0] if healthy else None}


def _rate(hits, n):
    low, high = wilson(hits, n) if n else (None, None)
    return {"hits": hits, "n": n, "low": low, "high": high}


def summarise(results):
    paired = [r for r in results if r["healthy"] is not None]
    out = {"runs": len(results), "no_healthy_window": [r["run"] for r in results if r["healthy"] is None], "methods": {}}
    for m in METHODS:
        out["methods"][m] = {"fault": _rate(sum(bool(r["fault"][m]) for r in results), len(results)),
                             "healthy": _rate(sum(bool(r["healthy"][m]) for r in paired), len(paired)),
                             "new": _rate(sum(bool(set(r["fault"][m]) - set(r["healthy"][m])) for r in paired), len(paired))}
    off = [r["off"] for r in results if r["off"] is not None]
    out["start"] = {"located": len(off), "near": sum(d <= NEAR for d in off), "median": median(off) if off else None}
    out["named"] = {part: Counter(s for r in results if r[part] for s in r[part]["full"]).most_common() for part in ("healthy", "fault")}
    return out


def run(folder, jobs=1, pool=ProcessPoolExecutor):
    runs, left_out = [], []
    for path in sorted(Path(folder).glob("*/*.csv")):
        if path.parent.name == "anomaly-free":
            continue
        name, (header, rows, start) = "%s/%s" % (path.parent.name, path.stem), load(path.read_bytes())
        if start is None or start < TRAIN:
            left_out.append(name)
        else:
            runs.append((rows[0][0], name, header, rows, start))
    runs.sort()
    cut = [(r[3], r[4]) for r in runs]
    items = [(r[1], "same", r[2], same(r[3], r[4])) for r in runs] + [(r[1], "other", r[2], other(cut, k)) for k, r in enumerate(runs)]
    if jobs > 1:
        with pool(jobs) as workers:
            results = list(workers.map(one, items))
    else:
        results = [one(i) for i in items]
    return {"left_out": left_out, "plans": {p: summarise([r for r in results if r["plan"] == p]) for p in PLANS}, "runs": results}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder")
    parser.add_argument("--jobs", type=int, default=1)
    args = parser.parse_args(argv)
    print(json.dumps(run(args.folder, args.jobs), indent=1))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
