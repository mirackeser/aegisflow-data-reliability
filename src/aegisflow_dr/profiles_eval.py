# SPDX-License-Identifier: Apache-2.0
"""Measurement of the context profiles (``profiles``) against the fixed comparison on generated files.

Each group has four worlds, seeded by the group number. ``temp_c`` follows the context of the world, ``flow_lpm`` never
does. Both have their own autoregressive noise; the swing of the pattern is 1.5 to 4 times that noise.

- ``daily``: a daily cycle, one reading every 10 minutes; references are five separate days;
- ``weekly``: lower at the weekend, hourly; references are three separate weeks;
- ``mode``: a column ``state`` (0, 1) that switches every 10 to 40 records and moves the level; references are five days;
- ``flat``: no pattern at all, otherwise like ``daily``. A profile found here is a false one.

New files, per world where it applies:

- ``clean``: another healthy file like the references;
- ``part``: healthy, but it covers something else: only eight hours of the day, only a weekend, or 95% of the time in one mode;
- ``offset_0.5`` / ``offset_1``: from a random record on ``temp_c`` reads higher by that many reference standard deviations
  (the pattern is part of that deviation);
- ``part_offset_1``: both;
- ``labels``: the values are right but the context is not: the clock is six hours off (``daily``), or the two mode names
  are swapped (``mode``).

Reported: files in which the faulty sensor is named, and healthy files in which any of the two sensors is named, by the
fixed layers (reference comparison, in-file checks that the references do not raise, change point and drift; findings
on ``state`` or on the number of records do not count) and by the context profile. The rules, sizes and groups
were fixed before the first run. Scope: generated data, patterns and faults by the authors of the module.
Run: ``python -m aegisflow_dr.profiles_eval [--groups N] [--jobs N] [--json]``.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import datetime as dt
import json
import math
from random import Random
from statistics import median, pstdev

from . import profiles
from .baseline import build_baseline
from .check_evaluation import wilson
from .profiling import profile_csv
from .twin_eval import per_sensor

VERSION = "1"
FIRST, GROUPS = 1600, 40
SENSORS = ("temp_c", "flow_lpm")
FAULTS = ("offset_0.5", "offset_1", "part_offset_1", "labels")
WORLDS = {"daily": ("clean", "part") + FAULTS, "weekly": ("clean", "part") + FAULTS[:3], "mode": ("clean", "part") + FAULTS,
          "flat": ("clean", "offset_0.5", "offset_1")}
REFERENCES = {"daily": 5, "weekly": 3, "mode": 5, "flat": 5}
START = dt.datetime(2026, 3, 2)  # a Monday


def _noise(rng, n):
    out, value = [], rng.gauss(0, 1)
    for _ in range(n):
        value = 0.8 * value + rng.gauss(0, 0.6)
        out.append(value)
    return out


def make(world, group, file, part=False, wrong_labels=False):
    """{"ts": [...], "temp_c": [...], "flow_lpm": [...]} and ``state`` in the world ``mode``."""
    swing, phase = Random("profiles:%s:%d" % (world, group)).uniform(1.5, 4), Random("phase:%d" % group).uniform(0, 24)
    rng = Random("profiles:%s:%d:%d:%s" % (world, group, file, part))
    step = dt.timedelta(hours=1) if world == "weekly" else dt.timedelta(minutes=10)
    begin = START + dt.timedelta(days=7 * file if world == "weekly" else file)
    n = 168 if world == "weekly" else 144
    if part and world == "weekly":
        begin, n = begin + dt.timedelta(days=5), 48
    elif part and world == "daily":
        begin, n = begin + dt.timedelta(hours=8 * rng.randrange(3)), 48
    times = [begin + i * step for i in range(n)]
    level, state = [0.0] * n, []
    if world == "daily":
        level = [swing * math.sin(2 * math.pi * (t.hour + t.minute / 60 - phase) / 24) for t in times]
    elif world == "weekly":
        level = [-2 * swing * (t.weekday() >= 5) for t in times]
    elif world == "mode":
        while len(state) < n:
            state += [int(rng.random() < (0.95 if part else 0.5))] * rng.randint(10, 40)
        state = state[:n]
        level = [2 * swing * s for s in state]
    if wrong_labels and world == "daily":
        times = [t + dt.timedelta(hours=6) for t in times]
    elif wrong_labels:
        state = [1 - s for s in state]
    out = {"ts": [t.isoformat() for t in times], "temp_c": [50 + a + b for a, b in zip(level, _noise(rng, n))],
           "flow_lpm": [20 + v for v in _noise(rng, n)]}
    return {**out, "state": state} if state else out


def csv_bytes(columns):
    rows = zip(*([v if isinstance(v, str) else str(v) if isinstance(v, int) else "%.4f" % v for v in c] for c in columns.values()))
    return ("\n".join([",".join(columns)] + [",".join(r) for r in rows]) + "\n").encode()


def current(world, group, variant, refs):
    """(new file, true start of the fault or None)."""
    columns = make(world, group, REFERENCES[world] + 2, variant.startswith("part"), variant == "labels")
    if "offset" not in variant:
        return columns, None
    n = len(columns["ts"])
    start = Random("start:%s:%d:%s" % (world, group, variant)).randint(n // 5, n // 2)
    shift = float(variant.rsplit("_", 1)[1]) * pstdev([v for r in refs for v in r["temp_c"]])
    columns["temp_c"] = [v + shift * (i >= start) for i, v in enumerate(columns["temp_c"])]
    return columns, start + 1


def one(group):
    cases = []
    for world, variants in WORLDS.items():
        refs = [make(world, group, i) for i in range(REFERENCES[world])]
        payloads = [csv_bytes(r) for r in refs]
        base = build_baseline(payloads)
        usual = {(f["check"], f["column"]) for p in payloads for f in profile_csv(p)["findings"]}
        for variant in variants:
            columns, start = current(world, group, variant, refs)
            payload = csv_bytes(columns)
            found = {s["sensor"]: s for s in profiles.describe(payloads, payload)["sensors"]}
            departs = [n for n in SENSORS if found[n]["status"] == "departs"]
            delay = found["temp_c"]["departures"][0]["first_record"] - start if start and "temp_c" in departs else None
            cases.append({"world": world, "variant": variant, "fixed": sorted(per_sensor(payloads, base, usual, payload) & set(SENSORS)),
                          "profile": departs, "delay": delay, "contexts": {n: found[n].get("contexts", []) for n in SENSORS}})
    return cases


def run(groups=GROUPS, first=FIRST, jobs=1):
    numbers = range(first, first + groups)
    if jobs > 1:
        with ProcessPoolExecutor(jobs) as pool:
            return [c for part in pool.map(one, numbers, chunksize=2) for c in part]
    return [c for g in numbers for c in one(g)]


def _rate(hits, n):
    low, high = wilson(hits, n)
    return {"hits": hits, "n": n, "low": low, "high": high}


RIGHT = {"daily": "hour", "weekly": "weekday", "mode": "mode:state"}


def summarise(cases):
    out = {"files": {}, "contexts": {}}
    for world, variants in WORLDS.items():
        rows = [c for c in cases if c["world"] == world]
        for variant in variants:
            part = [c for c in rows if c["variant"] == variant]
            out["files"][world, variant] = {m: _rate(sum("temp_c" in c[m] if variant in FAULTS else bool(c[m]) for c in part), len(part))
                                            for m in ("fixed", "profile")}
            delays = [c["delay"] for c in part if c["delay"] is not None]
            out["files"][world, variant]["delay"] = median(delays) if delays else None
        clean = [c for c in rows if c["variant"] == "clean"]
        out["contexts"][world] = {
            "right": _rate(sum(c["contexts"]["temp_c"] == [RIGHT[world]] for c in clean), len(clean)) if world in RIGHT else None,
            "false": _rate(sum(bool(set(c["contexts"][n]) - {RIGHT.get(world) if n == "temp_c" else None}) for c in clean for n in SENSORS), 2 * len(clean))}
    return out


def _show(rate):
    return "%d/%d (%.0f–%.0f%%)" % (rate["hits"], rate["n"], 100 * rate["low"], 100 * rate["high"])


def markdown(summary, groups=GROUPS, first=FIRST):
    lines = ["Groups %d-%d, version %s." % (first, first + groups - 1, VERSION), "",
             "| World | New file | Right answer | Fixed layers name a sensor | Context profile names a sensor | First record named minus true start (median) |", "|---|---|---|---|---|---|"]
    for (world, variant), item in summary["files"].items():
        lines.append("| %s | %s | %s | %s | %s | %s |" % (world, variant, "temp_c" if variant in FAULTS else "none", _show(item["fixed"]),
                                                    _show(item["profile"]), "–" if item["delay"] is None else "%g" % item["delay"]))
    lines += ["", "| World | Only the right context for temp_c | Sensors given a context they do not follow |", "|---|---|---|"]
    for world, item in summary["contexts"].items():
        lines.append("| %s | %s | %s |" % (world, _show(item["right"]) if item["right"] else "–", _show(item["false"])))
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--groups", type=int, default=GROUPS)
    parser.add_argument("--jobs", type=int, default=1, help="processes; the numbers do not depend on it")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    summary = summarise(run(args.groups, jobs=args.jobs))
    if args.json:
        summary["files"] = {"/".join(k): v for k, v in summary["files"].items()}
    print(json.dumps(summary, indent=2) if args.json else markdown(summary, args.groups))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
