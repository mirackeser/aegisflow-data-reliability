# SPDX-License-Identifier: Apache-2.0
"""Measurement of the reference update proposal (``adaptive.propose``) on generated processes that really change.

Each group is a process written like ``baseline_eval``'s generator (the same daily cycle, noise and sampling, seeded
by the group number) but long enough for ten batches of 400 records. Batches 0-2 are the first reference set; batches 3-9 are new files. ``temp_c`` really changes from batch 3 on,
with no fault: in the ``step`` setting it moves once by ``STEP_SD`` and stays there (a new operating point); in the
``drift`` setting it rises by ``DRIFT_SD`` per batch; the ``none`` setting changes nothing (the control). ``s`` is the
sd of the first reference set.

Three ways to keep the reference, over the same batches:

- ``fixed``: the first reference set is kept;
- ``add`` and ``restart``: when a batch has a finding, the simulated person (who knows nothing is broken) marks it a
  false alarm, and the proposal of that mode is saved if it is ``ready``. Nothing else changes the reference.

Per setting and way: *false alarms*, clean batches with a finding; *faults found*, two faulty copies of every batch
(``pressure_kpa`` ten times larger from the middle of the file on, ``flow_lpm`` raised by ``FAULT_SD`` s) flagged on
their column against the reference that way holds at that batch. A third measurement asks what happens when the person
is wrong: each faulty copy of each batch (also a ``temp_c`` stuck from the middle on) is marked a false alarm against
the first reference set, and the ``add`` proposal is checked: *blocked* is the share that ``propose`` refuses, with
its reasons.

The settings, the fault sizes, ``adaptive.MAX_MOVE_SD`` and the group range were fixed before the measurement. The
``restart`` mode and the ``none`` control were added after a trial on two groups (1000-1001), which showed that ``add``
only helps after a step once the old files have left the set; the full run was made after that change. Scope:
generated series, one changing sensor, faults written by the same authors. Rates carry their counts and a Wilson 95%
interval. Run: ``python -m aegisflow_dr.adaptive_eval [--groups N] [--json]``.
"""
import argparse
import datetime as dt
import json
import math
from collections import Counter
from random import Random
from statistics import pstdev

from . import adaptive, baseline, baseline_eval as be
from .check_evaluation import wilson

VERSION = "1"
# Fresh group numbers: earlier measurements use 0-119, 300-359, 400-459, 600-639, 700-739 and 900-979.
FIRST, GROUPS, BATCHES, START = 1000, 40, 10, 3
STEP_SD, DRIFT_SD, FAULT_SD = 1.5, 0.5, 1.5
SETTINGS = ("none", "step", "drift")
WAYS = ("fixed", "add", "restart")
FAULTS = ("unit", "offset")
WRONG = ("unit", "offset", "stuck")
INDEX = {"temp_c": 1, "pressure_kpa": 2, "flow_lpm": 3}


def _process(group):
    """Record ``i`` of the group's process as [datetime, temp, pressure, flow] cells, as ``baseline_eval._process``."""
    rng = Random("adaptive-eval:%d" % group)
    amplitude, sigma, phase = rng.choice((1.0, 3.0)), rng.choice((0.2, 0.5)), rng.random() * 6.28
    noise_rng = Random("adaptive-eval:%d:noise" % group)
    noise = [(noise_rng.gauss(0, sigma), noise_rng.gauss(0, 1), noise_rng.gauss(0, 1)) for _ in range(BATCHES * be.BATCH)]

    def record(i):
        t, p, f = noise[i]
        return [be.START + dt.timedelta(seconds=be.STEP_SECONDS * i),
                "%.3f" % (20 + amplitude * math.sin(2 * math.pi * i / be.PERIOD + phase) + t), "%.3f" % (100 + p),
                "%.3f" % (5 + f)]

    return record


def batches(group, setting):
    """The ten batches of a group as row lists, with the real change of ``setting`` on temp_c, and s per column."""
    record = _process(group)
    rows = [[record(k * be.BATCH + j) for j in range(be.BATCH)] for k in range(BATCHES)]
    sd = {name: pstdev([float(r[i]) for b in rows[:START] for r in b]) for name, i in INDEX.items()}
    for k in range(START, BATCHES):
        move = {"none": 0, "step": STEP_SD, "drift": DRIFT_SD * (k - START + 1)}[setting]
        for row in rows[k]:
            row[1] = "%.3f" % (float(row[1]) + move * sd["temp_c"])
    return rows, sd


def fault(rows, kind, sd):
    """A copy of a batch with one fault: unit (pressure x 10 from the middle), offset (flow + FAULT_SD s), stuck
    (temp_c holds the middle value from the middle on)."""
    out, start = [list(r) for r in rows], len(rows) // 2
    for j, row in enumerate(out):
        if kind == "unit" and j >= start:
            row[2] = "%.3f" % (float(row[2]) * 10)
        elif kind == "offset":
            row[3] = "%.3f" % (float(row[3]) + FAULT_SD * sd["flow_lpm"])
        elif kind == "stuck" and j >= start:
            row[1] = out[start][1]
    return out


COLUMN = {"unit": "pressure_kpa", "offset": "flow_lpm", "stuck": "temp_c"}


def _found(record, payload, column=None):
    findings = baseline.compare(record, payload)["findings"]
    return any(f.get("column") == column for f in findings) if column else bool(findings)


def run_group(group, setting):
    rows, sd = batches(group, setting)
    payloads = [be._csv(b) for b in rows]
    held = {way: payloads[:START] for way in WAYS}
    out = []
    for k in range(START, BATCHES):
        for way in WAYS:
            record = baseline.build_baseline(held[way])
            alarm = _found(record, payloads[k])
            found = {kind: _found(record, be._csv(fault(rows[k], kind, sd)), COLUMN[kind]) for kind in FAULTS}
            saved = False
            if way != "fixed" and alarm:
                saved = adaptive.propose(held[way], payloads[k], mode=way)["status"] == "ready"
                if saved:
                    held[way] = [payloads[k]] if way == "restart" else (held[way] + [payloads[k]])[-baseline.MAX_REFERENCES:]
            out.append({"group": group, "setting": setting, "batch": k, "way": way, "alarm": alarm, "found": found,
                        "saved": saved})
    wrong = []
    for k in range(START, BATCHES):
        for kind in WRONG:
            proposal = adaptive.propose(payloads[:START], be._csv(fault(rows[k], kind, sd)))
            wrong.append({"group": group, "setting": setting, "batch": k, "kind": kind,
                          "blocked": proposal["status"] == "blocked", "reasons": proposal["reasons"]})
    return out, wrong


def run(groups=GROUPS, first=FIRST):
    rows, wrong = [], []
    for group in range(first, first + groups):
        for setting in SETTINGS:
            a, b = run_group(group, setting)
            rows += a
            wrong += b
    return rows, wrong


def _rate(hits, n):
    low, high = wilson(hits, n) if n else (None, None)
    return {"hits": hits, "n": n, "rate": round(hits / n, 4) if n else None,
            "low": round(low, 4) if n else None, "high": round(high, 4) if n else None}


def summarise(rows, wrong):
    ways = {}
    for setting in SETTINGS:
        for way in WAYS:
            mine = [r for r in rows if r["setting"] == setting and r["way"] == way]
            ways["%s/%s" % (setting, way)] = {
                "alarms": _rate(sum(r["alarm"] for r in mine), len(mine)),
                "by_batch": {k: sum(r["alarm"] for r in mine if r["batch"] == k) for k in range(START, BATCHES)},
                "found": {kind: _rate(sum(r["found"][kind] for r in mine), len(mine)) for kind in FAULTS},
                "saved": sum(r["saved"] for r in mine)}
    blocked = {}
    for kind in WRONG:
        mine = [w for w in wrong if w["kind"] == kind]
        blocked[kind] = {"blocked": _rate(sum(w["blocked"] for w in mine), len(mine)),
                         "reasons": dict(sorted(Counter(r for w in mine for r in w["reasons"]).items()))}
    return {"ways": ways, "wrong": blocked}


def _show(rate):
    if not rate["n"]:
        return "n/a"
    return "%d/%d (%.1f%%, [%.1f, %.1f])" % (rate["hits"], rate["n"], 100 * rate["rate"], 100 * rate["low"],
                                             100 * rate["high"])


def markdown(summary, groups=GROUPS, first=FIRST):
    lines = ["Groups %d-%d, version %s." % (first, first + groups - 1, VERSION), "",
             "| Setting / way | False alarms | By batch 3-9 | Unit error found | Offset found | Sets saved |",
             "|---|---|---|---|---|---|"]
    for key, item in summary["ways"].items():
        lines.append("| %s | %s | %s | %s | %s | %d |" % (
            key, _show(item["alarms"]), " ".join(str(v) for v in item["by_batch"].values()),
            _show(item["found"]["unit"]), _show(item["found"]["offset"]), item["saved"]))
    lines += ["", "| Wrongly judged fault | Proposal blocked | Reasons |", "|---|---|---|"]
    for kind, item in summary["wrong"].items():
        reasons = ", ".join("%s %d" % pair for pair in item["reasons"].items()) or "none"
        lines.append("| %s | %s | %s |" % (kind, _show(item["blocked"]), reasons))
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--groups", type=int, default=GROUPS)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    summary = summarise(*run(args.groups))
    print(json.dumps(summary, indent=2) if args.json else markdown(summary, args.groups))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
