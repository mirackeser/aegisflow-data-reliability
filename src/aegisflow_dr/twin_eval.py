# SPDX-License-Identifier: Apache-2.0
"""Measurement of the sensor data twin (``twin``) on a generated process.

Each group is one machine: a ``load`` (a slow cycle plus an autoregressive wander) drives ``current_a``, ``temp_c`` and
``pressure_kpa``, each with its own noise; ``humidity`` wanders on its own. Three healthy reference files and one new
file per variant, 400 records each, seeded by the group number:

- ``clean``: nothing changes;
- ``process``: from a random record on the load is higher by one standard deviation. Every sensor is right, so nothing
  should be reported by the twin, however much the levels move;
- ``offset_0.5`` / ``offset_1`` / ``offset_2``: from a random record on one of the three driven sensors reads higher by
  that many of its reference standard deviations;
- ``stuck``: from a random record on, one driven sensor repeats its last value with its usual noise, for 120 records;
- ``both``: the process change and an ``offset_1`` in the same file;
- ``alone``: ``humidity`` reads 2 standard deviations higher. No other sensor follows it, so it has no twin;
- ``curved_clean`` / ``curved_process`` / ``curved_offset_1``: the same as above on a machine whose pressure follows the
  load along a curve.

Reported per variant: files where the twin departs, where it isolates the faulty sensor, where it isolates another one,
and where the per-sensor layers (reference comparison, in-file checks the references do not raise, change points) flag
the faulty sensor or, for ``clean`` and ``process``, any sensor.

What-if: in a further file the load is set 1 standard deviation higher for the whole file, and the expected levels of
two sensors at the level the third really shows are compared with their real levels (``common``). In ``valve`` only the
first sensor is moved, by hand, without the load: the references say nothing about that case, and the numbers show how
wrong the same answer is there. ``still`` is the answer "nothing changes".

The first run (groups 1300-1339, without the curved machine) gave the same picture for the variants, but the real level
lay inside the what-if interval in only 9 of 80 answers: the slope came from single records, whose noise makes it too
flat. It now comes from means of 20 records. The second run (groups 1340-1379) added the curved machine, and there the
twin blamed the healthy pressure sensor in 11 of 40 process changes. The model may now follow a curve when that cuts
the held-out error of the references by 5% or more. The measurement was made again on new groups after each change.

Scope: mostly linear relations and generated data, written by the authors of the module. Rates carry a Wilson 95% interval.
Run: ``python -m aegisflow_dr.twin_eval [--groups N] [--jobs N] [--json]``.
"""
import argparse
import datetime as dt
import json
import math
from concurrent.futures import ProcessPoolExecutor
from random import Random
from statistics import fmean, median, pstdev

from . import segments, twin
from .baseline import build_baseline, compare
from .check_evaluation import wilson
from .profiling import profile_csv

VERSION = "1"
# Fresh group numbers: earlier measurements use 0-199, 300-359, 400-459, 600-639, 700-739, 900-979, 1000-1039,
# 1100-1139, 1200-1279, 1300-1379 (earlier runs, see above) and 3000-3029.
FIRST, GROUPS, RECORDS, REFERENCES = 1380, 40, 400, 3
OFFSETS = {"offset_0.5": 0.5, "offset_1": 1.0, "offset_2": 2.0, "both": 1.0, "alone": 2.0, "curved_offset_1": 1.0}
VARIANTS = ("clean", "process", "offset_0.5", "offset_1", "offset_2", "stuck", "both", "alone", "curved_clean", "curved_process",
            "curved_offset_1")
FAULTY = tuple(v for v in VARIANTS if not v.endswith(("clean", "process")))
CURVE = -4.0  # pressure per squared unit of load on the curved machine
STUCK = 120
START = dt.datetime(2026, 1, 1)
# name: (level, change per unit of load, noise). The noise is a quarter of what the load adds.
DRIVEN = {"current_a": (12.0, 2.0, 0.5), "temp_c": (45.0, 6.0, 1.5), "pressure_kpa": (300.0, -20.0, 5.0)}
HUMIDITY = (50.0, 4.0)
NAMES = (*DRIVEN, "humidity")


def _wander(rng, level=0.0):
    """400 values of about unit standard deviation: a cycle of random phase plus an autoregressive part."""
    phase, state, out = rng.uniform(0, 2 * math.pi), rng.gauss(0, 0.7), []
    for i in range(RECORDS):
        state = 0.95 * state + rng.gauss(0, 0.7 * math.sqrt(1 - 0.95 ** 2))
        out.append(level + math.sin(2 * math.pi * i / 97 + phase) + state)
    return out


def _healthy(variant):
    return "curved_reference" if variant.startswith("curved") else "reference"


def values(group, variant, file=0, load_shift=0.0):
    """({sensor: values}, the faulty sensor or None, the first faulty record or None)."""
    rng = Random("twin-eval:%d:%s:%d" % (group, variant, file))
    load, start = _wander(rng, load_shift), rng.randint(100, 250)
    if variant in ("process", "both", "curved_process"):
        load = [u + (1.2 if i >= start else 0) for i, u in enumerate(load)]  # 1.2 is the standard deviation of the load
    out = {n: [base + gain * u + rng.gauss(0, noise) for u in load] for n, (base, gain, noise) in DRIVEN.items()}
    if variant.startswith("curved"):
        out["pressure_kpa"] = [p + CURVE * u * u for p, u in zip(out["pressure_kpa"], load)]
    out["humidity"] = [HUMIDITY[0] + HUMIDITY[1] * u for u in _wander(rng)]
    if variant not in FAULTY:
        return out, None, None
    sensor = "humidity" if variant == "alone" else rng.choice(sorted(DRIVEN))
    if variant == "stuck":
        held, noise = out[sensor][start - 1], DRIVEN[sensor][2]
        for i in range(start, start + STUCK):
            out[sensor][i] = held + rng.gauss(0, noise)
    else:
        spread = pstdev(v for r in range(REFERENCES) for v in values(group, _healthy(variant), r)[0][sensor])
        for i in range(start, RECORDS):
            out[sensor][i] += OFFSETS[variant] * spread
    return out, sensor, start + 1


def csv_bytes(columns, file=0):
    rows = [",".join([(START + dt.timedelta(minutes=file * RECORDS + i)).isoformat()] + ["%.4f" % columns[n][i] for n in NAMES])
            for i in range(RECORDS)]
    return ("\n".join(["ts," + ",".join(NAMES)] + rows) + "\n").encode()


def per_sensor(references, base, usual, current):
    """The sensors that a check of one sensor flags."""
    out = {f["column"] for f in compare(base, current)["findings"]}
    out |= {f["column"] for f in profile_csv(current)["findings"] if (f["check"], f["column"]) not in usual}
    return out | {column for column, _ in segments.flagged(segments.describe(base, current, references))}


def _what_if(described, seen, sensor):
    """Per other driven sensor (expected level, low, high, level without a change, real level) at the level seen."""
    level = {s["sensor"]: s["reference"]["mean"] for s in described["sensors"]}
    step, out = seen[sensor] - level[sensor], []
    for e in described["effects"]:
        if e["from"] == sensor and e["to"] in DRIVEN:
            ends = sorted((e["low"] * step, e["high"] * step))
            out.append((level[e["to"]] + e["slope"] * step, level[e["to"]] + ends[0], level[e["to"]] + ends[1], level[e["to"]], seen[e["to"]], e["to"]))
    return out


def _references(group, healthy):
    files = [csv_bytes(values(group, healthy, r)[0], r) for r in range(REFERENCES)]
    return files, build_baseline(files), {(f["check"], f["column"]) for r in files for f in profile_csv(r)["findings"]}


def one(group):
    """(cases, what-if answers) of one machine."""
    cases, answers = [], []
    known = {healthy: _references(group, healthy) for healthy in ("reference", "curved_reference")}
    for variant in VARIANTS:
        columns, sensor, start = values(group, variant)
        references, base, usual = known[_healthy(variant)]
        current = csv_bytes(columns, REFERENCES)
        got, flagged = twin.describe(references, current), per_sensor(references, base, usual, current)
        departing = {s["sensor"]: s["departures"][0]["first_record"] for s in got["sensors"] if s["status"] == "departs"}
        cases.append({"group": group, "variant": variant, "sensor": sensor, "start": start, "departing": sorted(departing),
                      "isolated": got["isolated"], "layers": sensor in flagged if sensor else bool(flagged),
                      "delay": departing[sensor] - start if sensor in departing else None})
    references = known["reference"][0]
    healthy = [values(group, "reference", r)[0] for r in range(REFERENCES)]
    described, spread = twin.describe(references, references[0]), {n: pstdev(v for h in healthy for v in h[n]) for n in DRIVEN}
    levels = {kind: {n: fmean(v) for n, v in values(group, kind, 0, shift)[0].items()} for kind, shift in (("common", 1.2), ("valve", 0))}
    levels["valve"]["current_a"] += spread["current_a"]
    for kind, seen in levels.items():
        for expected, low, high, still, real, name in _what_if(described, seen, "current_a"):
            answers.append({"kind": kind, "error": abs(expected - real) / spread[name], "still": abs(still - real) / spread[name],
                            "inside": low <= real <= high})
    return cases, answers


def run(groups=GROUPS, first=FIRST, jobs=1):
    todo = range(first, first + groups)
    if jobs > 1:
        with ProcessPoolExecutor(jobs) as pool:
            parts = list(pool.map(one, todo))
    else:
        parts = [one(group) for group in todo]
    return [c for cases, _ in parts for c in cases], [a for _, answers in parts for a in answers]


def _rate(hits, n):
    low, high = wilson(hits, n)
    return {"hits": hits, "n": n, "low": low, "high": high}


def summarise(cases, answers):
    variants, what_if = {}, {}
    for variant in VARIANTS:
        rows = [c for c in cases if c["variant"] == variant]
        n, delays = len(rows), [c["delay"] for c in rows if c["delay"] is not None]
        variants[variant] = {"departs": _rate(sum(bool(c["departing"]) for c in rows), n),
                             "isolated": _rate(sum(c["isolated"] is not None and c["isolated"] == c["sensor"] for c in rows), n),
                             "wrong": _rate(sum(c["isolated"] is not None and c["isolated"] != c["sensor"] for c in rows), n),
                             "layers": _rate(sum(c["layers"] for c in rows), n),
                             "delay": median(delays) if delays else None}
    for kind in ("common", "valve"):
        rows = [a for a in answers if a["kind"] == kind]
        what_if[kind] = {"error": median(a["error"] for a in rows), "still": median(a["still"] for a in rows),
                         "inside": _rate(sum(a["inside"] for a in rows), len(rows))}
    return {"variants": variants, "what_if": what_if}


def _show(rate):
    return "%d/%d [%.0f–%.0f%%]" % (rate["hits"], rate["n"], 100 * rate["low"], 100 * rate["high"])


def markdown(summary, groups=GROUPS, first=FIRST):
    lines = ["Groups %d-%d, version %s." % (first, first + groups - 1, VERSION), "",
             "| Variant | Twin departs | Faulty sensor isolated | Another sensor isolated | Per-sensor layers | First window minus true start (median) |",
             "|---|---|---|---|---|---|"]
    for variant, item in summary["variants"].items():
        lines.append("| %s | %s | %s | %s | %s | %s |" % (
            variant, _show(item["departs"]), _show(item["isolated"]) if variant in FAULTY else "–", _show(item["wrong"]), _show(item["layers"]),
            "–" if item["delay"] is None else "%g" % item["delay"]))
    lines += ["", "| What if | Median error (sd) | Error of \"nothing changes\" (sd) | Real level inside the interval |", "|---|---|---|---|"]
    for kind, item in summary["what_if"].items():
        lines.append("| %s | %.2f | %.2f | %s |" % (kind, item["error"], item["still"], _show(item["inside"])))
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--groups", type=int, default=GROUPS)
    parser.add_argument("--jobs", type=int, default=1, help="processes; the numbers do not depend on it")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    summary = summarise(*run(args.groups, jobs=args.jobs))
    print(json.dumps(summary, indent=2) if args.json else markdown(summary, args.groups))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
