# SPDX-License-Identifier: Apache-2.0
"""Measurement of declared process rules (``relations``: range, rate, responds) on a generated cooling loop.

Each group is one process of 400 records, one per minute, seeded by the group number. ``pump`` is 0 or 1 in blocks of
random length; ``flow`` goes to 5 while the pump runs and to 0 while it does not, half of the way per record; ``temp``
falls towards 20 while the pump runs and rises towards 30 while it does not, slowly. Every sensor has noise. The
faults keep every value inside the range the sensor also has when nothing is wrong, so a check of one sensor against
its whole reference has little to see:

- ``leak``: from a random pump stop on, flow stays at 2 while the pump is off;
- ``slow_valve``: from a random pump start on, flow follows the pump 12 records late;
- ``dead_start``: at one random pump start, flow stays at 0 for the whole block;
- ``jump``: for 6 records, temp reads 3 higher or lower, towards the middle of its range.

The rules a person who knows the loop would write, fixed before the measurement: flow at most 0.8 while the pump is
below 0.5, after 6 records of settling; flow at least 4 while it is above 0.5, after 6 records; temp changes at most
1.5 per record; when the pump rises by 0.5 or more, flow rises by 3 or more within 5 records.

Three detectors run on every file: ``per_sensor`` (the reference comparison, the change points, and the in-file checks
that the reference does not raise as well, on the sensor that has the fault), ``inferred`` (the window relations the
references show) and ``rules`` (any declared rule). A process that switches raises per-sensor findings without a
fault, so each fault is shown next to how often the same sensor is flagged in the clean files. The same rules are also
given wrong limits (``WRONG``: flow at most 0 with the pump off, temp at most 0.1 per record, a rise of 4.5 within 1
record): the page asks the person to review a rule that the reference breaks too, and the last number is how many
broken wrong rules it says that of.

The first run (groups 1200-1239) counted any per-sensor finding on any sensor. It flagged every clean file, because
the reference has the same level shifts at every pump change, so its numbers meant nothing; and one of the ``WRONG``
rules was not wrong. Both were corrected and the measurement was made on new groups. No rule, limit or threshold of a
check was changed.

Scope, stated plainly: the rules and the process are written by the same authors, so this shows what rules can add when
they are right, not how often people write right ones. Generated series only. Rates carry their counts and a Wilson
95% interval. Run: ``python -m aegisflow_dr.rules_eval [--groups N] [--json]``.
"""
import argparse
import datetime as dt
import json
from random import Random

from . import relations, segments
from .baseline import build_baseline, compare
from .check_evaluation import wilson
from .profiling import profile_csv

VERSION = "1"
# Fresh group numbers: earlier measurements use 0-199, 300-359, 400-459, 600-639, 700-739, 900-979, 1000-1039,
# 1100-1139, 1200-1239 (the first run) and 3000-3029.
FIRST, GROUPS, RECORDS = 1240, 40, 400
VARIANTS = ("clean", "leak", "slow_valve", "dead_start", "jump")
FAULTY = VARIANTS[1:]
SENSOR = {"leak": "flow", "slow_valve": "flow", "dead_start": "flow", "jump": "temp"}
DETECTORS = ("per_sensor", "inferred", "rules")
LEAK, LATE, JUMP, JUMP_RECORDS = 2.0, 12, 3.0, 6
START = dt.datetime(2026, 1, 1)
OFF, ON = {"column": "pump", "below": 0.5, "settle": 6}, {"column": "pump", "above": 0.5, "settle": 6}
RULES = {"flow": {"rules": [{"kind": "range", "max": 0.8, "when": OFF}, {"kind": "range", "min": 4, "when": ON}]},
         "temp": {"rules": [{"kind": "rate", "max_change": 1.5}]},
         "pump": {"rules": [{"kind": "responds", "other": "flow", "sign": "positive", "rise": 0.5, "change": 3, "within": 5}]}}
WRONG = {"flow": {"rules": [{"kind": "range", "max": 0, "when": OFF}]},
         "temp": {"rules": [{"kind": "rate", "max_change": 0.1}]},
         "pump": {"rules": [{"kind": "responds", "other": "flow", "sign": "positive", "rise": 0.5, "change": 4.5, "within": 1}]}}


def _pump(rng):
    state, out = rng.randint(0, 1), []
    while len(out) < RECORDS:
        out += [state] * (rng.randint(30, 60) if state else rng.randint(20, 40))
        state = 1 - state
    return out[:RECORDS]


def series(group, variant, file=1):
    """(rows as text, the first faulty record or None) of one generated file."""
    rng = Random("rules-eval:%d:%s:%d" % (group, variant, file))
    pump = _pump(rng)  # two blocks last at most 100 records, so the middle 200 always hold a start and a stop
    starts = [i for i in range(100, 300) if pump[i] > pump[i - 1]]
    stops = [i for i in range(100, 300) if pump[i] < pump[i - 1]]
    first = {"clean": None, "leak": rng.choice(stops), "slow_valve": rng.choice(starts), "dead_start": rng.choice(starts),
             "jump": rng.randint(100, 299)}[variant]
    flow, temp, level, heat = [], [], 5.0 * pump[0], 25.0
    for i in range(RECORDS):
        drive = pump[i]
        if variant == "slow_valve" and i >= first:
            drive = pump[max(first - 1, i - LATE)]
        if variant == "dead_start" and i >= first and all(pump[first:i + 1]):
            drive = 0
        target = 5.0 * drive
        if variant == "leak" and i >= first and not pump[i]:
            target = LEAK
        level += (target - level) / 2
        heat += ((20 if pump[i] else 30) - heat) / 25
        flow.append(level + rng.gauss(0, 0.1))
        temp.append(heat + rng.gauss(0, 0.15))
    if variant == "jump":
        towards = 1 if temp[first] < 25 else -1
        for i in range(first, first + JUMP_RECORDS):
            temp[i] += towards * JUMP
    rows = [[(START + dt.timedelta(minutes=i + file * RECORDS)).isoformat(), str(pump[i]), "%.3f" % flow[i], "%.3f" % temp[i]]
            for i in range(RECORDS)]
    return rows, None if first is None else first + 1


def csv_bytes(rows):
    return ("\n".join(["ts,pump,flow,temp"] + [",".join(r) for r in rows]) + "\n").encode()


def detect(reference, current):
    """(the sensors a per-sensor layer flags, whether an inferred relation is broken, the declared findings)."""
    base = build_baseline([reference])
    usual = {(f["check"], f["column"]) for f in profile_csv(reference)["findings"]}
    sensors = {f["column"] for f in compare(base, current)["findings"]}
    sensors |= {f["column"] for f in profile_csv(current)["findings"] if (f["check"], f["column"]) not in usual}
    sensors |= {column for column, _ in segments.flagged(segments.describe(base, current, [reference]))}
    found = relations.describe([reference], current, RULES)["findings"]
    declared = [f for f in found if f["category"] != "relationship"]
    return sensors, len(found) > len(declared), declared


def run(groups=GROUPS, first=FIRST):
    cases, wrong = [], []
    for group in range(first, first + groups):
        reference = csv_bytes(series(group, "clean", 0)[0])
        for variant in VARIANTS:
            rows, start = series(group, variant)
            current = csv_bytes(rows)
            sensors, inferred, declared = detect(reference, current)
            cases.append({"group": group, "variant": variant, "start": start, "sensors": sorted(s or "" for s in sensors),
                          "flags": {"per_sensor": SENSOR.get(variant) in sensors, "inferred": inferred, "rules": bool(declared)},
                          "kinds": sorted({f["kind"] for f in declared}),
                          "first": min((f["first_record"] for f in declared), default=None)})
            if variant == "clean":
                wrong += [{"kind": f["kind"], "review": bool(f["references_broken"])}
                          for f in relations.describe([reference], current, WRONG)["findings"] if f["category"] != "relationship"]
    return cases, wrong


def _rate(hits, n):
    low, high = wilson(hits, n) if n else (None, None)
    return {"hits": hits, "n": n, "low": low, "high": high}


def summarise(cases, wrong):
    by_variant, kinds, delays = {}, {}, {}
    clean = [c for c in cases if c["variant"] == "clean"]
    for variant in VARIANTS:
        rows = [c for c in cases if c["variant"] == variant]
        by_variant[variant] = {d: _rate(sum(c["flags"][d] for c in rows), len(rows)) for d in DETECTORS}
        sensor = SENSOR.get(variant)
        by_variant[variant]["per_sensor_clean"] = _rate(sum(sensor in c["sensors"] if sensor else bool(c["sensors"]) for c in clean), len(clean))
        kinds[variant] = {k: sum(k in c["kinds"] for c in rows) for k in ("range", "rate", "responds")}
        late = sorted(c["first"] - c["start"] for c in rows if c["start"] is not None and c["first"] is not None)
        delays[variant] = {"median": late[len(late) // 2], "earliest": late[0], "latest": late[-1]} if late else None
    return {"by_variant": by_variant, "kinds": kinds, "delays": delays,
            "wrong_rules": _rate(sum(w["review"] for w in wrong), len(wrong))}


def _show(rate):
    return "%d/%d [%.0f–%.0f%%]" % (rate["hits"], rate["n"], 100 * rate["low"], 100 * rate["high"]) if rate["n"] else "n/a"


def markdown(summary, groups=GROUPS, first=FIRST):
    lines = ["Groups %d-%d, version %s." % (first, first + groups - 1, VERSION), "",
             "| Variant | Per-sensor layers, faulty sensor | Same sensor, clean files | Inferred relations | Declared rules | Range / rate / response rule broken | "
             "First record named minus true start (median, range) |", "|---|---|---|---|---|---|---|"]
    for variant in VARIANTS:
        item, kinds, delay = summary["by_variant"][variant], summary["kinds"][variant], summary["delays"][variant]
        lines.append("| %s | %s | %s | %s | %d / %d / %d | %s |" % (
            variant, _show(item["per_sensor"]) if variant in FAULTY else "–", _show(item["per_sensor_clean"]), " | ".join(_show(item[d]) for d in DETECTORS[1:]), kinds["range"], kinds["rate"],
            kinds["responds"], "–" if delay is None else "%d (%d to %d)" % (delay["median"], delay["earliest"], delay["latest"])))
    lines += ["", "Wrong rules that the reference breaks too: %s." % _show(summary["wrong_rules"])]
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
