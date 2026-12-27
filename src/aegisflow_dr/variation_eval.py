# SPDX-License-Identifier: Apache-2.0
"""Measurement of three second looks: the references' own variation (``variation``), the twin before a correction, and pairs
that are related by chance.

The files, the faults and the scoring are those of ``methods_eval`` on new groups. ``full`` is the full system as
measured there. ``variation`` leaves out a sensor whose only evidence is a distribution shift that the references show
among themselves as well (``variation.usual``). On the page the finding stays and gets a sentence; leaving it out here
measures how often that sentence would be right and how often it would stand beside a real fault.

The idea came from the healthy files that were flagged in groups 1500-1529. The margin is the one ``segments`` already
used, and it was fixed before the run on the groups below. Scope: generated data and faults by the authors of the
module, three references per group.

The second measurement asks for whom A30 proposes a correction (``sensor_team.corrections``) when the process moves, or
one sensor has an offset or a unit error, in the coupled world. ``without`` is the rule before, ``with`` leaves sensors
whose twin still agrees with the others to a person. The defect was seen on groups 1500-1529 (6 healthy sensors in 3
of 30 process changes).

The third asks how often A21 (``sensor_team.cross_sensor``) reports a broken pair or a timing shift, before and after it
asks whether the pair is related in most windows of the references and whether the references agree on the lag. The
defect was seen on the same groups (3 of 30 clean files each); two weaker rules were tried and dropped on groups
1830-1929. Rates carry a Wilson 95% interval.
Run: ``python -m aegisflow_dr.variation_eval [--groups N] [--jobs N] [--json]``.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json

from . import methods_eval as me, segments, sensor_team, twin, variation
from .baseline import build_baseline, compare
from .check_evaluation import wilson
from .hypotheses import investigate
from .profiling import profile_csv

VERSION = "1"
FIRST, GROUPS = 1700, 30
SYSTEMS = ("full", "variation")
FIRST_PAIR, GROUPS_PAIR, VARIANTS_PAIR = 1930, 100, ("clean", "process", "noise", "stuck", "clock")
FIRST_FIX, GROUPS_FIX, VARIANTS_FIX = 1730, 100, ("process", "offset", "unit")


def one(group):
    cases = []
    for world, variants in me.WORLDS.items():
        refs = me.references(world, group)
        payloads = [me.csv_bytes(r, i) for i, r in enumerate(refs)]
        base = build_baseline(payloads)
        usual = {(f["check"], f["column"]) for p in payloads for f in profile_csv(p)["findings"]}
        clean = None
        for variant in variants:
            columns, sensors, _ = me.current(world, group, variant, refs)
            payload = me.csv_bytes(columns, me.REFERENCES)
            said, inside, _ = me.layers(payloads, base, usual, payload)
            comparison, evidence = compare(base, payload), {}
            for f in comparison["findings"] + [f for f in inside["profile"]["findings"] if (f["check"], f["column"]) not in usual]:
                evidence.setdefault(f["column"], []).append(f["check"])
            for column, kind in segments.flagged(inside["segments"]):
                evidence.setdefault(column, []).append(kind)
            explained = variation.usual(variation.describe(payloads, comparison), evidence)
            named = {"full": sorted(said["full"]), "variation": sorted(set(said["full"]) - set(explained))}
            clean = clean or named  # the first variant is the clean file
            cases.append({"world": world, "variant": variant, "sensors": sensors, "named": named,
                          "found": {s: bool((set(named[s]) - set(clean[s])) & set(sensors)) for s in SYSTEMS}})
    return cases


def run(groups=GROUPS, first=FIRST, jobs=1):
    numbers = range(first, first + groups)
    if jobs > 1:
        with ProcessPoolExecutor(jobs) as pool:
            return [c for part in pool.map(one, numbers) for c in part]
    return [c for g in numbers for c in one(g)]


def proposals(group):
    """(variant, faulty sensors, columns with a proposed correction without and with the twin) of one group's files."""
    refs, out = me.references("coupled", group), []
    payloads = [me.csv_bytes(r, i) for i, r in enumerate(refs)]
    base = build_baseline(payloads)
    for variant in VARIANTS_FIX:
        columns, sensors, _ = me.current("coupled", group, variant, refs)
        payload = me.csv_bytes(columns, me.REFERENCES)
        given = investigate(base, payload), base, profile_csv(payload), segments.describe(base, payload, payloads)
        together = [s["sensor"] for s in twin.describe(payloads, payload)["sensors"] if s["status"] == "agrees"]
        out.append((variant, sensors, *([c["column"] for c in sensor_team.corrections(*given, t)["corrections"]] for t in ((), together))))
    return out


def run_proposals(groups=GROUPS_FIX, first=FIRST_FIX, jobs=1):
    numbers = range(first, first + groups)
    if jobs > 1:
        with ProcessPoolExecutor(jobs) as pool:
            return [c for part in pool.map(proposals, numbers) for c in part]
    return [c for g in numbers for c in proposals(g)]


def summarise_proposals(cases):
    """{variant: {rule: files with a correction for a faulty sensor, and for a healthy one}}."""
    out = {}
    for variant in VARIANTS_FIX:
        rows = [c for c in cases if c[0] == variant]
        out[variant] = {rule: {"faulty": _rate(sum(bool(set(c[i]) & set(c[1])) for c in rows), len(rows)),
                               "healthy": _rate(sum(bool(set(c[i]) - set(c[1])) for c in rows), len(rows))}
                        for i, rule in ((2, "without"), (3, "with"))}
    return out


def _broken_before(p):
    return p["current_r"] is None or abs(p["current_r"] - p["reference_r"]) >= sensor_team.BROKEN


def _shifted_before(p):
    gain = abs(p["current_r_at_lag"] or 0) - abs(p["current_r_at_reference_lag"] or 0)
    return p["current_lag"] is not None and abs(p["current_lag"] - p["reference_lag"]) >= sensor_team.LAG_MIN and gain >= sensor_team.LAG_GAIN


def pairs(group):
    """(variant, broken before, broken now, shifted before, shifted now) of one group's files."""
    refs, out = me.references("coupled", group), []
    payloads = [me.csv_bytes(r, i) for i, r in enumerate(refs)]
    for variant in VARIANTS_PAIR:
        columns = me.current("coupled", group, variant, refs)[0]
        found = sensor_team.cross_sensor(payloads, me.csv_bytes(columns, me.REFERENCES))
        before = [any(map(rule, found["related_pairs"])) for rule in (_broken_before, _shifted_before)]
        out.append((variant, before[0], bool(found["broken"]), before[1], bool(found["timing_shifts"])))
    return out


def run_pairs(groups=GROUPS_PAIR, first=FIRST_PAIR, jobs=1):
    numbers = range(first, first + groups)
    if jobs > 1:
        with ProcessPoolExecutor(jobs) as pool:
            return [c for part in pool.map(pairs, numbers) for c in part]
    return [c for g in numbers for c in pairs(g)]


def summarise_pairs(cases):
    names = ("broken_before", "broken", "shifted_before", "shifted")
    return {v: {name: _rate(sum(c[i] for c in rows), len(rows)) for i, name in enumerate(names, 1)}
            for v in VARIANTS_PAIR for rows in [[c for c in cases if c[0] == v]]}


def _rate(hits, n):
    low, high = wilson(hits, n)
    return {"hits": hits, "n": n, "low": low, "high": high}


def summarise(cases):
    faults, out = [c for c in cases if c["sensors"]], {"systems": {}, "lost": {}}
    for s in SYSTEMS:
        healthy = {v: [c for c in cases if c["variant"] == v] for v in ("clean", "process")}
        out["systems"][s] = {
            "found": _rate(sum(c["found"][s] for c in faults), len(faults)),
            "exact": _rate(sum(c["named"][s] == c["sensors"] for c in faults), len(faults)),
            **{v: _rate(sum(bool(c["named"][s]) for c in part), len(part)) for v, part in healthy.items()}}
    for c in faults:
        if c["found"]["full"] and not c["found"]["variation"]:
            out["lost"][c["variant"]] = out["lost"].get(c["variant"], 0) + 1
    out["wrong_note"] = _rate(sum(bool((set(c["named"]["full"]) - set(c["named"]["variation"])) & set(c["sensors"]))
                                  for c in faults), len(faults))
    return out


def _show(rate):
    return "%d/%d (%.0f–%.0f%%)" % (rate["hits"], rate["n"], 100 * rate["low"], 100 * rate["high"])


def markdown(summary, fixes, related, groups=GROUPS, first=FIRST):
    lines = ["Groups %d-%d, version %s." % (first, first + groups - 1, VERSION), "",
             "| System | Faults found | Exactly the faulty sensor | Clean files flagged | Process changes flagged |",
             "|---|---|---|---|---|"]
    for s, r in summary["systems"].items():
        lines.append("| %s | %s |" % (s, " | ".join(_show(r[k]) for k in ("found", "exact", "clean", "process"))))
    lost = ", ".join("%s %d" % pair for pair in sorted(summary["lost"].items())) or "none"
    lines += ["", "Faults no longer found, by kind: %s. The note stood on a faulty sensor in %s files." % (
        lost, _show(summary["wrong_note"])), "",
        "| New file | Twin asked | Correction proposed for the faulty sensor | For a healthy sensor |", "|---|---|---|---|"]
    for variant, rules in fixes.items():
        for rule, r in rules.items():
            lines.append("| %s | %s | %s | %s |" % (variant, {"with": "yes", "without": "no"}[rule],
                                                    "–" if variant == "process" else _show(r["faulty"]), _show(r["healthy"])))
    lines += ["", "| New file | Broken pair, before | Broken pair, now | Timing shift, before | Timing shift, now |", "|---|---|---|---|---|"]
    lines += ["| %s | %s |" % (v, " | ".join(_show(r) for r in item.values())) for v, item in related.items()]
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--groups", type=int, default=GROUPS)
    parser.add_argument("--fix-groups", type=int, default=GROUPS_FIX)
    parser.add_argument("--pair-groups", type=int, default=GROUPS_PAIR)
    parser.add_argument("--jobs", type=int, default=1, help="processes; the numbers do not depend on it")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    summary = summarise(run(args.groups, jobs=args.jobs))
    fixes = summarise_proposals(run_proposals(args.fix_groups, jobs=args.jobs))
    related = summarise_pairs(run_pairs(args.pair_groups, jobs=args.jobs))
    print(json.dumps({**summary, "corrections": fixes, "pairs": related}, indent=2) if args.json
          else markdown(summary, fixes, related, args.groups))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
