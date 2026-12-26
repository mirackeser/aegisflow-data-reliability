# SPDX-License-Identifier: Apache-2.0
"""Measurement of the counterfactual evidence (``counterfactual.explain``) on planted faults with a known extent.

Each *group* is one process from ``baseline_eval``'s generator, seeded by the group number: three reference batches
of 400 records form the baseline and the next 400 records are the new file. One column per group and variant, drawn
from a seeded generator, gets one variant; ``s`` is the reference sd of the column and ``t`` a seeded record index in
[150, 250] (so both parts have at least ``baseline.MIN_VALUES`` values):

=================  =============================================  ==================
Variant            Change                                         Expected outcome
=================  =============================================  ==================
``offset_late``    + 1.5 s from record t + 1 on                   ``from_split``
``unit_late``      x 10 from record t + 1 on                      ``from_split``
``noise_late``     noise added so the sd is 3 s, from t + 1 on    ``from_split``
``offset_early``   + 1.5 s on records 1 to t only                 ``until_split``
``offset_all``     + 1.5 s on every record                        ``no_change_point``
``offset_step``    + 1.5 s on every record, + 1.5 s more from t+1 ``throughout``
``clean``          nothing                                        no finding
=================  =============================================  ==================

Per variant, over the files where the changed column has a ``distribution_shift`` finding:

- *expected outcome*: the item's outcome is the expected one;
- *split placed*: for outcomes with a split, the split record is within ``TOLERANCE`` records of t + 1;
- *other columns*: items on a column that was not changed (and for ``clean``, any item).

The tolerance was fixed before the measurement. Scope: generated series, faults written by the same authors, no real
sensors. Rates carry their counts and a Wilson 95% interval. Run:
``python -m aegisflow_dr.counterfactual_eval [--groups N] [--first G] [--json]``.
"""
import argparse
import json
from random import Random
from statistics import pstdev

from . import baseline, baseline_eval as be, counterfactual, segments
from .check_evaluation import wilson

VERSION = "1"
# Fresh group numbers: baseline_eval 0-59, hypotheses_eval 60-119, multifault_eval 300-359 and 400-459.
FIRST, GROUPS = 600, 40
COLUMNS = ("temp_c", "pressure_kpa", "flow_lpm")
INDEX = {"temp_c": 1, "pressure_kpa": 2, "flow_lpm": 3}
STARTS, TOLERANCE, OFFSET_SD, NOISE_SD = (150, 250), 10, 1.5, 3.0
EXPECTED = {"offset_late": "from_split", "unit_late": "from_split", "noise_late": "from_split",
            "offset_early": "until_split", "offset_all": "no_change_point", "offset_step": "throughout", "clean": None}
VARIANTS = tuple(EXPECTED)
SPLIT = ("from_split", "until_split", "throughout", "neither_part")


def _change(rows, i, variant, sd, start, rng):
    """Apply ``variant`` to column ``i`` of ``rows`` in place."""
    extra = (NOISE_SD ** 2 - 1) ** 0.5 * sd
    for j, row in enumerate(rows):
        value, late = float(row[i]), j >= start
        if variant == "offset_late" and late or variant == "offset_early" and not late or variant == "offset_all":
            value += OFFSET_SD * sd
        elif variant == "unit_late" and late:
            value *= 10
        elif variant == "noise_late" and late:
            value += rng.gauss(0, extra)
        elif variant == "offset_step":
            value += OFFSET_SD * sd * (2 if late else 1)
        row[i] = "%.3f" % value


def scenario(group, variant):
    """(reference payloads, new file, changed column or None, t) of one case."""
    record = be._process(group)
    references = [[record(k * be.BATCH + j) for j in range(be.BATCH)] for k in range(be.REFERENCES)]
    rows = [record(be.REFERENCES * be.BATCH + j) for j in range(be.BATCH)]
    rng = Random("counterfactual-eval:%d:%s" % (group, variant))
    column, start = rng.choice(COLUMNS), rng.randint(*STARTS)
    if variant == "clean":
        return [be._csv(b) for b in references], be._csv(rows), None, start
    i = INDEX[column]
    _change(rows, i, variant, pstdev([float(r[i]) for b in references for r in b]), start, rng)
    return [be._csv(b) for b in references], be._csv(rows), column, start


def judge(references, current):
    record = baseline.build_baseline(references)
    return counterfactual.explain(record, current, baseline.compare(record, current),
                                  segments.describe(record, current, references))


def score(variant, column, start, explained):
    """One case: (scored, expected outcome, split placed or None, items on other columns)."""
    own = [item for item in explained["items"] if item["column"] == column]
    others = len(explained["items"]) - len(own)
    if not own:
        return False, False, None, others
    item = own[0]
    placed = abs(item["split_record"] - (start + 1)) <= TOLERANCE if item["outcome"] in SPLIT else None
    return True, item["outcome"] == EXPECTED[variant], placed, others


def run(groups=GROUPS, first=FIRST):
    cases = []
    for group in range(first, first + groups):
        for variant in VARIANTS:
            references, current, column, start = scenario(group, variant)
            explained = judge(references, current)
            scored, expected, placed, others = score(variant, column, start, explained)
            outcome = next((i["outcome"] for i in explained["items"] if i["column"] == column), None)
            cases.append({"group": group, "variant": variant, "column": column, "start": start, "scored": scored,
                          "expected": expected, "placed": placed, "others": others, "outcome": outcome})
    return cases


def _rate(hits, n):
    low, high = wilson(hits, n) if n else (None, None)
    return {"hits": hits, "n": n, "rate": round(hits / n, 4) if n else None,
            "ci95": [round(low, 4), round(high, 4)] if n else None}


def summarise(cases, first=FIRST):
    by = {}
    for variant in VARIANTS:
        rows = [c for c in cases if c["variant"] == variant]
        scored = [c for c in rows if c["scored"]]
        placed = [c for c in scored if c["placed"] is not None]
        outcomes = {}
        for c in scored:
            outcomes[c["outcome"]] = outcomes.get(c["outcome"], 0) + 1
        by[variant] = {"files": len(rows), "scored": len(scored),
                       "expected": _rate(sum(c["expected"] for c in scored), len(scored)),
                       "placed": _rate(sum(c["placed"] for c in placed), len(placed)),
                       "other_items": sum(c["others"] for c in rows), "outcomes": dict(sorted(outcomes.items()))}
    scored = [c for c in cases if c["scored"]]
    return {"version": VERSION, "first": first, "groups": len({c["group"] for c in cases}), "tolerance": TOLERANCE,
            "by_variant": by, "expected": _rate(sum(c["expected"] for c in scored), len(scored)),
            "other_items": sum(c["others"] for c in cases)}


def _show(rate):
    if not rate["n"]:
        return "n/a"
    return "%d/%d (%.0f%%) [%.0f–%.0f%%]" % (rate["hits"], rate["n"], 100 * rate["rate"], 100 * rate["ci95"][0],
                                            100 * rate["ci95"][1])


def markdown(summary):
    lines = ["| Variant | Expected | Files | Scored | Expected outcome | Split placed | Items on other columns | Outcomes |",
             "|---|---|---|---|---|---|---|---|"]
    for variant in VARIANTS:
        row = summary["by_variant"][variant]
        outcomes = ", ".join("%s %d" % item for item in row["outcomes"].items()) or "none"
        lines.append("| %s | %s | %d | %d | %s | %s | %d | %s |" % (
            variant, EXPECTED[variant] or "no finding", row["files"], row["scored"], _show(row["expected"]),
            _show(row["placed"]), row["other_items"], outcomes))
    lines += ["", "All scored files: expected outcome %s; items on columns that were not changed: %d." % (
        _show(summary["expected"]), summary["other_items"])]
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--groups", type=int, default=GROUPS)
    parser.add_argument("--first", type=int, default=FIRST)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    summary = summarise(run(args.groups, args.first), args.first)
    return json.dumps(summary, indent=2) if args.json else markdown(summary)


if __name__ == "__main__":  # pragma: no cover
    print(main())
