# SPDX-License-Identifier: Apache-2.0
"""How many healthy reference files are enough? The same new files, judged against 1, 3 or 5 references.

The coupled world of ``methods_eval`` on groups that nothing else uses: healthy files, process changes and four faults.
The new file is the same for every count; only the references differ (the first 1, 3 or 5 of the group). ``full`` counts
every sensor named by any layer, ``variation`` leaves out a lone distribution shift that lies within the references' own
variation (``aegisflow_dr.variation``, needs three files). A fault is found when a faulty sensor is named that the healthy
file of the same group does not name. The question came from groups 1700-1759. Rates carry a Wilson 95% interval.
Run: ``python -m aegisflow_dr.reference_count_eval [--groups N] [--jobs N] [--json]``.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json

from . import methods_eval as me, segments, twin_eval, variation
from .baseline import build_baseline, compare
from .check_evaluation import wilson
from .profiling import profile_csv

VERSION = "1"
FIRST, GROUPS, COUNTS = 2330, 100, (1, 3, 5)
VARIANTS = ("clean", "process", "offset", "unit", "noise", "stuck")
SYSTEMS = ("full", "variation")


def one(group):
    held = [twin_eval.values(group, "reference", i)[0] for i in range(max(COUNTS))]
    files, cases = [me.csv_bytes(r, i) for i, r in enumerate(held)], []
    fresh = {}
    for variant in VARIANTS:  # planted against the first three references, as in methods_eval, for every count
        columns, sensors, _ = me.current("coupled", group, variant, held[:me.REFERENCES])
        fresh[variant] = me.csv_bytes(columns, max(COUNTS)), sensors
    for count in COUNTS:
        payloads = files[:count]
        base = build_baseline(payloads)
        usual = {(f["check"], f["column"]) for p in payloads for f in profile_csv(p)["findings"]}
        clean = None
        for variant, (payload, sensors) in fresh.items():
            said, inside, _ = me.layers(payloads, base, usual, payload)
            comparison, evidence = compare(base, payload), {}
            for f in comparison["findings"] + [f for f in inside["profile"]["findings"] if (f["check"], f["column"]) not in usual]:
                evidence.setdefault(f["column"], []).append(f["check"])
            for column, kind in segments.flagged(inside["segments"]):
                evidence.setdefault(column, []).append(kind)
            explained = variation.usual(variation.describe(payloads, comparison), evidence)
            named = {"full": sorted(said["full"]), "variation": sorted(set(said["full"]) - set(explained))}
            clean = clean or named  # the first variant is the clean file
            cases.append({"count": count, "variant": variant, "sensors": sensors, "named": named,
                          "found": {s: bool((set(named[s]) - set(clean[s])) & set(sensors)) for s in SYSTEMS}})
    return cases


def run(groups=GROUPS, first=FIRST, jobs=1):
    numbers = range(first, first + groups)
    if jobs > 1:
        with ProcessPoolExecutor(jobs) as pool:
            return [c for part in pool.map(one, numbers) for c in part]
    return [c for g in numbers for c in one(g)]


def summarise(cases):
    """{count: {system: {clean, process, found, exact: [hits, files]}}}."""
    out = {}
    for count in COUNTS:
        rows, out[count] = [c for c in cases if c["count"] == count], {}
        faults = [c for c in rows if c["sensors"]]
        for s in SYSTEMS:
            flagged = {v: [bool(c["named"][s]) for c in rows if c["variant"] == v] for v in ("clean", "process")}
            out[count][s] = {**{v: [sum(x), len(x)] for v, x in flagged.items()},
                             "found": [sum(c["found"][s] for c in faults), len(faults)],
                             "exact": [sum(c["named"][s] == c["sensors"] for c in faults), len(faults)]}
    return out


def markdown(summary):
    def show(hits, n):
        low, high = wilson(hits, n)
        return "%d/%d (%.0f–%.0f%%)" % (hits, n, 100 * low, 100 * high)
    lines = ["| References | System | Clean files flagged | Process changes flagged | Faults found | Exactly the faulty sensor |", "|---|---|---|---|---|---|"]
    for count, systems in summary.items():
        for name, row in systems.items():
            lines.append("| %d | %s | %s |" % (count, name, " | ".join(show(*row[k]) for k in ("clean", "process", "found", "exact"))))
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--groups", type=int, default=GROUPS)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    summary = summarise(run(args.groups, jobs=args.jobs))
    print(json.dumps(summary, indent=1) if args.json else markdown(summary))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
