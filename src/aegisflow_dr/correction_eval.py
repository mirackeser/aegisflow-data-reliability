# SPDX-License-Identifier: Apache-2.0
"""Measurement of the proposed corrections with and without the twin's size (``aegisflow_dr.twin_fix``).

The files, faults and references are the coupled world of ``methods_eval``, on groups that nothing else uses. For
every new file both rules propose corrections:

- ``level``: ``sensor_team.corrections``, which also leaves sensors that moved with the others to a person;
- ``twin``: the same after ``twin_fix.refine``.

Per file: ``right`` (the faulty sensor, the right operation, within 25% of the planted size), ``off`` (a faulty sensor,
but another size, or a fault that no subtraction or division repairs), ``healthy`` (a sensor without a fault) and
``none``. A file with several proposals counts for each kind it has. ``error`` is the distance from the planted size.
The rule and its limits were set on groups 1730-1769. Rates carry a Wilson 95% interval.
Run: ``python -m aegisflow_dr.correction_eval [--groups N] [--jobs N] [--json]``.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from statistics import median, pstdev

from . import methods_eval as me, segments, sensor_team, twin, twin_fix
from .baseline import build_baseline
from .check_evaluation import wilson
from .hypotheses import investigate
from .profiling import profile_csv

VERSION = "1"
FIRST, GROUPS = 2230, 100
VARIANTS = ("clean", "process") + me.FAULTS
RULES, KINDS = ("level", "twin"), ("right", "off", "healthy", "none")
OFFSETS, NEAR = ("offset", "offset_spike", "two_offsets"), 0.25


def score(corrections, variant, sizes):
    """({kind}, [relative size errors of the proposals for shifted sensors]); ``sizes`` holds the faulty sensors' planted offsets."""
    kinds, errors = set(), []
    for item in corrections:
        if item["column"] not in sizes:
            kinds.add("healthy")
            continue
        planted, operation = (10.0, "divide") if variant == "unit" else (sizes[item["column"]], "subtract")
        if variant != "unit" and variant not in OFFSETS or item["operation"] != operation:
            kinds.add("off")
            continue
        error = abs(item["value"] / planted - 1)
        errors += [error] if operation == "subtract" else []
        kinds.add("right" if error <= NEAR else "off")
    return kinds or {"none"}, errors


def one(group):
    refs = me.references("coupled", group)
    payloads = [me.csv_bytes(r, i) for i, r in enumerate(refs)]
    base, cases = build_baseline(payloads), []
    for variant in VARIANTS:
        columns, sensors, _ = me.current("coupled", group, variant, refs)
        payload = me.csv_bytes(columns, me.REFERENCES)
        investigation, twins = investigate(base, payload), twin.describe(payloads, payload)
        together = [s["sensor"] for s in twins["sensors"] if s["status"] == "agrees"]
        level = sensor_team.corrections(investigation, base, profile_csv(payload), segments.describe(base, payload, payloads), together)
        sizes = {s: pstdev([v for r in refs for v in r[s]]) for s in sensors}
        found = {"level": level, "twin": twin_fix.refine(level, investigation, payloads, payload, twins)}
        for rule in RULES:
            kinds, errors = score(found[rule]["corrections"], variant, sizes)
            cases.append({"variant": variant, "rule": rule, "kinds": sorted(kinds), "errors": errors})
    return cases


def run(groups=GROUPS, first=FIRST, jobs=1):
    numbers = range(first, first + groups)
    if jobs > 1:
        with ProcessPoolExecutor(jobs) as pool:
            return [c for part in pool.map(one, numbers) for c in part]
    return [c for g in numbers for c in one(g)]


def summarise(cases):
    out = {}
    for variant in VARIANTS:
        out[variant] = {}
        for rule in RULES:
            rows = [c for c in cases if (c["variant"], c["rule"]) == (variant, rule)]
            errors = [e for c in rows for e in c["errors"]]
            out[variant][rule] = {"files": len(rows), **{k: sum(k in c["kinds"] for c in rows) for k in KINDS},
                                  "error": round(median(errors), 4) if errors else None}
    return out


def _show(k, n):
    low, high = wilson(k, n)
    return "%d/%d (%.0f–%.0f%%)" % (k, n, 100 * low, 100 * high)


def markdown(summary):
    lines = ["| New file | Right, before | Right, now | Wrong, before | Wrong, now | Healthy sensor, before "
             "| Healthy sensor, now | Median size error, now |", "|---|---|---|---|---|---|---|---|"]
    for variant, rules in summary.items():
        cells = [variant]
        for kind in ("right", "off", "healthy"):
            for r in (rules["level"], rules["twin"]):
                cells.append(str(r[kind]) if kind != "right" else _show(r[kind], r["files"]) if variant in OFFSETS + ("unit",) else "–")
        error = rules["twin"]["error"]
        lines.append("| %s |" % " | ".join(cells + ["–" if error is None else "%.1f%%" % (100 * error)]))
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
