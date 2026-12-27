# SPDX-License-Identifier: Apache-2.0
"""Measurement of the shared outages (``aegisflow_dr.outage``) on generated files with known silences.

Seven sensors: the four of ``twin_eval``'s machine and the three of ``baseline_eval``'s process, three healthy
reference files and one new file of 400 records. The silences of the new file, each 60 to 120 records long:

- ``clean``: none; ``device``: all seven sensors at once; ``module``: three seeded sensors at once;
- ``jitter``: as ``module``, but each sensor stops and returns 0 or 1 record later;
- ``module_own``: as ``module``, and one of the three is silent for 90 other records as well;
- ``single``: one sensor; ``separate``: two sensors, one after the other; ``scattered``: three sensors lose 100 records
  each, anywhere; ``staggered``: three sensors stop 10 records after each other and return together.

``right`` means: the event has exactly the silent sensors and begins within one record, or there is no event where none
is shared. ``cards`` counts the columns flagged for empty values, ``topics`` the same after the columns of one outage are put
together. ``hidden`` counts files in which a sensor with a loss of its own was put into an outage. The first run
(groups 2030-2129, silences from 3 records on) reported a chance event in 30 of 100 ``scattered`` files. The shortest
silence became 5 records and the groups here are new. The idea came from the real UCI data, so that data is not an unseen test. Rates carry a Wilson 95% interval.
Run: ``python -m aegisflow_dr.outage_eval [--groups N] [--jobs N] [--json]``.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from random import Random

from . import methods_eval as me, outage
from .baseline import build_baseline
from .check_evaluation import wilson

VERSION = "1"
FIRST, GROUPS = 2130, 100
VARIANTS = ("clean", "device", "module", "jitter", "module_own", "single", "separate", "scattered", "staggered")
SHARED = ("device", "module", "jitter", "module_own")


def healthy(group, file):
    a, b = me._healthy("coupled", group, file), me._healthy("separate", group, file)
    return {**{"m_" + n: v for n, v in a.items()}, **{"p_" + n: v for n, v in b.items()}}


def current(group, variant):
    """(columns, the sensors silent together, their first record or None, sensors with a loss of their own)."""
    rng, columns = Random("outage-eval:%d:%s" % (group, variant)), healthy(group, me.REFERENCES)
    names, length = sorted(columns), rng.randint(60, 120)
    three = sorted(rng.sample(names, 3))
    start = rng.randint(20, 150)

    def silence(name, first, last):
        columns[name][first:last] = [None] * (last - first)
    if variant == "device":
        for name in names:
            silence(name, start, start + length)
        return columns, names, start + 1, []
    if variant in ("module", "module_own", "jitter"):
        late = {n: rng.randint(0, 1) if variant == "jitter" else 0 for n in three}
        for name in three:
            silence(name, start + late[name], start + length + (rng.randint(0, 1) if variant == "jitter" else 0))
        if variant == "module_own":
            silence(three[0], 300, 390)
        return columns, three, start + min(late.values()) + 1, three[:1] if variant == "module_own" else []
    if variant == "single":
        silence(three[0], start, start + length)
    elif variant == "separate":
        silence(three[0], start, start + length)
        silence(three[1], start + length + 5, start + 2 * length + 5)
    elif variant == "scattered":
        for name in three:
            for i in rng.sample(range(me.RECORDS), 100):
                columns[name][i] = None
    elif variant == "staggered":
        for k, name in enumerate(three):
            silence(name, start + 10 * k, start + length)
    alone = {"single": 1, "separate": 2, "scattered": 3, "staggered": 0}.get(variant, 0)
    return columns, [], None, three[:alone]


def one(group):
    base = build_baseline([me.csv_bytes(healthy(group, i), i) for i in range(me.REFERENCES)])
    cases = []
    for variant in VARIANTS:
        columns, together, start, alone = current(group, variant)
        found = outage.describe(base, me.csv_bytes(columns, me.REFERENCES))
        events, merged = found["events"], outage.groups(found)
        right = (len(events) == 1 and events[0]["sensors"] == together and abs(events[0]["first_record"] - start) <= 1
                 if together else not events)
        cards = len(found["explained"]) + len(found["own"])
        cases.append({"variant": variant, "right": right, "cards": cards, "topics": cards - sum(len(g) - 1 for g in merged),
                      "hidden": any(set(g) & set(alone) for g in merged)})
    return cases


def summarise(cases):
    out = {}
    for variant in VARIANTS:
        mine = [c for c in cases if c["variant"] == variant]
        out[variant] = {"files": len(mine), "right": sum(c["right"] for c in mine), "cards": sum(c["cards"] for c in mine),
                        "topics": sum(c["topics"] for c in mine), "hidden": sum(c["hidden"] for c in mine)}
    return {"version": VERSION, "variants": out}


def markdown(summary):
    def rate(k, n):
        low, high = wilson(k, n)
        return "%d/%d (%.0f–%.0f%%)" % (k, n, 100 * low, 100 * high)
    lines = ["| New file | Event as it was | Cards for empty values | Topics after putting outages together | Own loss hidden |",
             "|---|---|---|---|---|"]
    for variant, v in summary["variants"].items():
        lines.append("| %s | %s | %d | %d | %s |" % (variant, rate(v["right"], v["files"]), v["cards"], v["topics"],
                                                    rate(v["hidden"], v["files"])))
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Shared outages on generated files.")
    parser.add_argument("--groups", type=int, default=GROUPS)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    groups = range(FIRST, FIRST + args.groups)
    if args.jobs > 1:
        with ProcessPoolExecutor(args.jobs) as pool:
            parts = list(pool.map(one, groups))
    else:
        parts = [one(g) for g in groups]
    summary = summarise([c for part in parts for c in part])
    print(json.dumps(summary, indent=1) if args.json else markdown(summary))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
