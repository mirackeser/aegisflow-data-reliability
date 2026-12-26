# SPDX-License-Identifier: Apache-2.0
"""Measurement of the hypothesis loop when two simulated mechanisms act at once.

The hypothesis evaluation (``hypotheses_eval``) injects one mechanism into one column per case and says that combined
changes are not measured. This module measures them. Each *group* is one process from ``baseline_eval``'s generator
(``temp_c`` a seasonal wave plus noise, ``pressure_kpa`` = N(100, 1), ``flow_lpm`` = N(5, 1)), seeded by the group
number; three reference batches of 400 records form the baseline and the next 400 records are the current batch.

Six column mechanisms of the catalog, with the sizes of the hypothesis evaluation:

- ``unit_change``: the column x 10;
- ``calibration_offset``: + 1.5 x the reference sd of the column;
- ``noise_increase``: Gaussian noise added so the sd becomes 3 x the reference sd of the column;
- ``stuck_sensor``: records 150-399 hold the value of record 150;
- ``field_outage``: one contiguous run of 100 empty values starting at a seeded record in [50, 250];
- ``intermittent_loss``: 100 seeded scattered empty values.

Case kinds: ``clean`` (nothing injected); ``single`` (one mechanism on one column); ``pair`` (two mechanisms on two
different columns: all 15 pairs of the six); ``same_column`` (two mechanisms on one column, for three pairs that can act
together on one sensor); ``triple`` (three mechanisms, one on each column: all 20 triples). Columns are drawn per group
and case from a seeded generator.

Per case, with T the set of injected (mechanism, column) pairs:

- *top-1*: the first hypothesis of the record's ranking is supported and in T;
- *top-3*: at least one hypothesis of T is supported and among the first three of the ranking;
- *all found*: every hypothesis of T is supported (for pairs: both, for triples: all three);
- *all in top-3*: every hypothesis of T is supported and among the first three (equal to *all found* for singles);
- *wrong support*: a supported hypothesis outside T, other than ``genuine_change``;
- *abstained*: the record supports no mechanism (verdict ``none_supported`` or ``no_observations``);
- *truth refuted*: a probe refuted a hypothesis of T.

Every case is run twice: with the default probe budget and with the largest allowed one, to show whether the budget
or the probes limit the result. No threshold or budget default is changed here. Scope, stated plainly: simulated
mechanisms written by the same authors as the catalog, generated series, no real sensors, no root cause. Rates carry
their counts and a Wilson 95% interval. Run: ``python -m aegisflow_dr.multifault_eval [--groups N] [--first G] [--json]``.
"""
import argparse
import datetime as dt
import itertools
import json
from random import Random
from statistics import pstdev

from . import baseline, baseline_eval as be, hypotheses
from .check_evaluation import wilson

VERSION = "1"
# Fresh group numbers: baseline_eval uses 0-59 and hypotheses_eval 60-119; the generator is seeded by the number.
FIRST, GROUPS = 300, 60
COLUMNS = ("temp_c", "pressure_kpa", "flow_lpm")
INDEX = {"temp_c": 1, "pressure_kpa": 2, "flow_lpm": 3}
MECHANISMS = ("unit_change", "calibration_offset", "noise_increase", "stuck_sensor", "field_outage", "intermittent_loss")
PAIRS = tuple(itertools.combinations(MECHANISMS, 2))
TRIPLES = tuple(itertools.combinations(MECHANISMS, 3))
SAME_COLUMN = (("calibration_offset", "noise_increase"), ("unit_change", "field_outage"),
               ("stuck_sensor", "intermittent_loss"))
OFFSET_SD, NOISE_SD, STUCK_FROM, RUN, RUN_STARTS, LOSSES = 1.5, 3.0, 150, 100, (50, 250), 100
BUDGETS = (hypotheses.MAX_PROBES_DEFAULT, hypotheses.MAX_PROBES_LIMIT)
METRICS = ("top1", "top3", "all_found", "all_top3", "wrong_support", "abstained", "truth_refuted")
KINDS = ("clean", "single", "pair", "same_column", "triple")
SCOPE = ("Simulated mechanisms written by the same authors as the catalog, injected into generated series; no real "
         "sensors, no root cause, no model.")


def cases():
    """Every case name of a group, as (kind, mechanisms)."""
    out = [("clean", ())]
    out += [("single", (m,)) for m in MECHANISMS]
    out += [("pair", pair) for pair in PAIRS]
    out += [("same_column", pair) for pair in SAME_COLUMN]
    out += [("triple", triple) for triple in TRIPLES]
    return out


def _name(kind, mechanisms):
    return kind if kind == "clean" else "+".join(mechanisms) + (" (same column)" if kind == "same_column" else "")


def _columns(group, kind, mechanisms):
    """The columns of the injected mechanisms, drawn per group and case."""
    rng = Random("multifault-eval:%d:%s:columns" % (group, _name(kind, mechanisms)))
    if kind == "same_column":
        return (rng.choice(COLUMNS),) * 2
    return tuple(rng.sample(COLUMNS, len(mechanisms)))


def _inject(rows, mechanism, column, sd, rng):
    i = INDEX[column]
    if mechanism == "unit_change":
        for row in rows:
            if row[i]:
                row[i] = "%.3f" % (float(row[i]) * 10)
    elif mechanism == "calibration_offset":
        for row in rows:
            if row[i]:
                row[i] = "%.3f" % (float(row[i]) + OFFSET_SD * sd)
    elif mechanism == "noise_increase":
        extra = (NOISE_SD ** 2 - 1) ** 0.5 * sd
        for row in rows:
            if row[i]:
                row[i] = "%.3f" % (float(row[i]) + rng.gauss(0, extra))
    elif mechanism == "stuck_sensor":
        for row in rows[STUCK_FROM:]:
            row[i] = rows[STUCK_FROM][i]
    elif mechanism == "field_outage":
        start = rng.randint(*RUN_STARTS)
        for row in rows[start:start + RUN]:
            row[i] = ""
    else:  # intermittent_loss
        for j in rng.sample(range(len(rows)), LOSSES):
            rows[j][i] = ""


def scenario(group, kind, mechanisms):
    """Return (reference payloads, current payload, as_of, truth) for one case; truth is a set of (mechanism, column)."""
    record = be._process(group)
    references = [[record(k * be.BATCH + j) for j in range(be.BATCH)] for k in range(be.REFERENCES)]
    rows = [record(be.REFERENCES * be.BATCH + j) for j in range(be.BATCH)]
    columns = _columns(group, kind, mechanisms)
    rng = Random("multifault-eval:%d:%s" % (group, _name(kind, mechanisms)))
    for mechanism, column in zip(mechanisms, columns):
        sd = pstdev([float(r[INDEX[column]]) for batch in references for r in batch])
        _inject(rows, mechanism, column, sd, rng)
    as_of = (max(r[0] for r in rows) + dt.timedelta(seconds=be.DEFAULT_LAG)).isoformat()
    return [be._csv(batch) for batch in references], be._csv(rows), as_of, set(zip(mechanisms, columns))


def score(record, truth):
    """The metrics of one investigation record against the injected truth."""
    by_id = {h["id"]: h for h in record["hypotheses"]}
    ranked = [(by_id[i]["mechanism"], by_id[i]["column"], by_id[i]["status"]) for i in record["ranking"]]
    supported = {(m, c) for m, c, s in ranked if s == "supported"}
    top3 = {(m, c) for m, c, s in ranked[:3] if s == "supported"}
    status = {(m, c): s for m, c, s in ranked}
    wrong = sorted("%s/%s" % (m, c or "(no column)") for m, c in supported - truth if m != "genuine_change")
    return {"top1": bool(ranked) and ranked[0][2] == "supported" and ranked[0][:2] in truth,
            "top3": bool(truth & top3), "all_found": bool(truth) and truth <= supported,
            "all_top3": bool(truth) and truth <= top3, "wrong_support": bool(wrong),
            "abstained": record["verdict"] in ("none_supported", "no_observations"),
            "truth_refuted": any(status.get(key) == "refuted" for key in truth),
            "wrong": wrong, "verdict": record["verdict"], "stop": record["stop_reason"], "probes": record["budget"]["used"]}


def run(groups=GROUPS, first=FIRST):
    """Investigate every case of every group with each budget; return one row per (group, case, budget)."""
    out = []
    for group in range(first, first + groups):
        base = None
        for kind, mechanisms in cases():
            references, current, as_of, truth = scenario(group, kind, mechanisms)
            base = base or baseline.build_baseline(references)
            for budget in BUDGETS:
                record = hypotheses.investigate(base, current, as_of=as_of, max_probes=budget)
                out.append(dict(score(record, truth), group=group, kind=kind, case=_name(kind, mechanisms), budget=budget))
    return out


def _rate(hits, n):
    return {"hits": hits, "n": n, "rate": round(hits / n, 4) if n else None,
            "wilson95": [round(x, 4) for x in wilson(hits, n)] if n else None}


def _tally(rows):
    out = {metric: _rate(sum(r[metric] for r in rows), len(rows)) for metric in METRICS}
    out["stops"] = _count(r["stop"] for r in rows)
    out["probes_max"] = max((r["probes"] for r in rows), default=0)
    wrong = {}
    for r in rows:
        for label in r["wrong"]:
            wrong[label] = wrong.get(label, 0) + 1
    out["wrong_labels"] = dict(sorted(wrong.items(), key=lambda item: (-item[1], item[0])))
    return out


def _count(values):
    out = {}
    for value in values:
        out[value] = out.get(value, 0) + 1
    return dict(sorted(out.items()))


def summarise(rows, first=FIRST):
    groups = len({r["group"] for r in rows})
    out = {"version": VERSION, "scope": SCOPE, "groups": groups, "first_group": first, "budgets": list(BUDGETS),
           "by_kind": {}, "by_case": {}}
    for budget in BUDGETS:
        mine = [r for r in rows if r["budget"] == budget]
        out["by_kind"][str(budget)] = {kind: _tally([r for r in mine if r["kind"] == kind]) for kind in KINDS}
        out["by_case"][str(budget)] = {name: _tally([r for r in mine if r["case"] == name])
                                       for name in dict.fromkeys(r["case"] for r in mine)}
    return out


def _show(rate):
    if rate["rate"] is None:
        return "n/a"
    return "%d/%d (%.0f%%)" % (rate["hits"], rate["n"], rate["rate"] * 100)


def _interval(rate):
    if rate["rate"] is None:
        return "n/a"
    return "%.1f%% [%.1f–%.1f]" % (rate["rate"] * 100, rate["wilson95"][0] * 100, rate["wilson95"][1] * 100)


def markdown(summary):
    default, largest = (str(b) for b in summary["budgets"])
    out = ["| Kind | Budget | Cases | Top-1 | Top-3 | All found | All in top-3 | Wrong support | Abstained | Truth refuted |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for kind in KINDS:
        for budget in (default, largest):
            t = summary["by_kind"][budget][kind]
            out.append("| %s | %s | %d | " % (kind, budget, t["top1"]["n"]) +
                       " | ".join(_show(t[m]) for m in METRICS) + " |")
    out += ["", "Per case, default budget (%s probes):" % default, "",
            "| Case | Top-1 | Top-3 | All found | Wrong support | Abstained | Truth refuted | Stop reasons | Wrong hypotheses |",
            "|---|---|---|---|---|---|---|---|---|"]
    for name, t in summary["by_case"][default].items():
        stops = ", ".join("%s %d" % item for item in t["stops"].items())
        wrong = ", ".join("%s %d" % item for item in list(t["wrong_labels"].items())[:3]) or "none"
        out.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            name, _show(t["top1"]), _show(t["top3"]), _show(t["all_found"]), _show(t["wrong_support"]),
            _show(t["abstained"]), _show(t["truth_refuted"]), stops, wrong))
    out += ["", "Pairs on two columns, with 95% Wilson intervals:", "",
            "| Budget | Top-1 | Top-3 | Both found | Wrong support | Abstained |", "|---|---|---|---|---|---|"]
    for budget in (default, largest):
        t = summary["by_kind"][budget]["pair"]
        out.append("| %s | %s |" % (budget, " | ".join(_interval(t[m]) for m in
                                                   ("top1", "top3", "all_found", "wrong_support", "abstained"))))
    return "\n".join(out)


def main(argv=()):
    parser = argparse.ArgumentParser(prog="python -m aegisflow_dr.multifault_eval")
    parser.add_argument("--groups", type=int, default=GROUPS)
    parser.add_argument("--first", type=int, default=FIRST)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(list(argv))
    summary = summarise(run(groups=args.groups, first=args.first), first=args.first)
    return json.dumps(summary, indent=1, sort_keys=True) if args.json else markdown(summary)


if __name__ == "__main__":  # pragma: no cover
    import sys

    print(main(sys.argv[1:]))
