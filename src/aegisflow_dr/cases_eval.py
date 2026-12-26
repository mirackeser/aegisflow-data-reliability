# SPDX-License-Identifier: Apache-2.0
"""Measurement of the recall of earlier judged analyses (``cases.recall``) on simulated mechanisms.

The scenarios are the fourteen of ``hypotheses_eval`` (eleven catalog mechanisms, a clean batch and two changes outside
the catalog). A *library* is built from groups ``LIBRARY`` (900-939): every scenario is analysed once and saved with a
simulated verdict: ``false_alarm`` for the clean scenario, ``confirmed`` for every other one (each is a real change
that a person checking the plant would find). Each scenario of the *query* groups ``QUERIES`` (940-979) is then
analysed and searched in that library; library and query groups share no series. Per query scenario:

- *answered*: queries with at least one match, out of queries whose signature is not empty;
- *same at the top*: the best match comes from the same scenario, out of answered queries;
- *same in the list*: shown matches (at most ``cases.LIMIT``) from the same scenario, out of all shown matches;
- *verdict agrees*: the most frequent verdict among all matches is the one the query itself would get;
- *shown verdict right*: shown matches whose verdict is the one the query itself would get, out of all shown matches.

A second run gives a seeded ``FLIP`` share (20%) of the library the opposite verdict, as a person who judged wrongly
would, to show how much the verdict shown depends on every earlier verdict being right. A third run renames the
three sensor columns of the query groups (``RENAMED``, as another plant would name them) and searches the same library,
to show that the recall is per sensor name: only file-level findings can match across names.

The verdict rule, the flip share and the group ranges were fixed before the measurement; ``cases.MIN_SCORE`` was not
tuned on it.
Scope: generated series, mechanisms written by the same authors as the catalog, verdicts simulated from the known
scenario, the same three sensor columns in every group. A real case history is smaller, noisier and judged by people
who can be wrong, and columns differ between plants. Rates carry their counts and a Wilson 95% interval. Run:
``python -m aegisflow_dr.cases_eval [--groups N] [--json]``.
"""
import argparse
import json
from collections import Counter
from random import Random

from . import baseline, cases, hypotheses, hypotheses_eval as he
from .check_evaluation import wilson

VERSION = "1"
# Fresh group numbers: baseline_eval 0-59, hypotheses_eval 60-119, multifault_eval 300-359 and 400-459,
# counterfactual_eval 600-639 and 700-739.
LIBRARY_FIRST, QUERY_FIRST, GROUPS = 900, 940, 40
FLIP = 0.2
RENAMED = {"temp_c": "TT101", "pressure_kpa": "PT101", "flow_lpm": "FT101"}
SCENARIOS = he.SCENARIOS


def verdict_of(name):
    """The simulated verdict a person who knows the scenario gives."""
    return "false_alarm" if name == "clean" else "confirmed"


def _rename(payload):
    head, sep, rest = payload.partition(b"\n")
    names = [RENAMED.get(n, n) for n in head.decode().split(",")]
    return ",".join(names).encode() + sep + rest


def signature_of(group, name, renamed=False):
    references, current, as_of, _ = he.scenario(group, name)
    if renamed:
        references, current = [_rename(r) for r in references], _rename(current)
    record = baseline.build_baseline(references)
    return cases.signature(baseline.compare(record, current, as_of=as_of),
                           hypotheses.investigate(record, current, as_of=as_of))


def library(first=LIBRARY_FIRST, groups=GROUPS, flip=0.0):
    """Judged analyses of the library groups; ``saved_at`` follows the group order, so later groups are newer.

    With ``flip`` above 0 a seeded share of the items gets the opposite verdict."""
    items, rng = [], Random("cases-eval:flip")
    for number, group in enumerate(range(first, first + groups)):
        for name in SCENARIOS:
            items.append({"id": "%d:%s" % (group, name), "saved_at": "2026-12-%02dT00:00:00Z" % (1 + number % 28),
                          "file": name, "signature": signature_of(group, name), "verdict": verdict_of(name),
                          "note": ""})
    for item in items:
        if rng.random() < flip:
            item["verdict"] = "confirmed" if item["verdict"] == "false_alarm" else "false_alarm"
    return items


def score(name, found):
    """One query: (answered or None when the signature is empty, top same, shown same, shown, verdict agrees,
    shown verdict right)."""
    if not found["signature"]:
        return None, None, 0, 0, None, 0
    shown = found["matches"]
    if not shown:
        return False, None, 0, 0, None, 0
    tally = found["tally"]
    majority = max(cases.VERDICTS, key=lambda v: (tally[v], v == "confirmed"))
    same = sum(m["file"] == name for m in shown)
    right = sum(m["verdict"] == verdict_of(name) for m in shown)
    return True, shown[0]["file"] == name, same, len(shown), majority == verdict_of(name), right


def run(groups=GROUPS, library_first=LIBRARY_FIRST, query_first=QUERY_FIRST, flip=0.0, renamed=False):
    judged = library(library_first, groups, flip)
    rows = []
    for group in range(query_first, query_first + groups):
        for name in SCENARIOS:
            found = cases.recall(signature_of(group, name, renamed), judged)
            answered, top, same, shown, agrees, right = score(name, found)
            rows.append({"group": group, "scenario": name, "signature": found["signature"], "answered": answered,
                         "top_same": top, "same": same, "shown": shown, "agrees": agrees, "right": right,
                         "top": found["matches"][0]["file"] if found["matches"] else None})
    return rows


def _rate(hits, n):
    low, high = wilson(hits, n) if n else (None, None)
    return {"hits": hits, "n": n, "rate": round(hits / n, 4) if n else None,
            "low": round(low, 4) if n else None, "high": round(high, 4) if n else None}


def summarise(rows):
    out = {}
    for name in (*SCENARIOS, "all"):
        mine = [r for r in rows if name == "all" or r["scenario"] == name]
        signed = [r for r in mine if r["answered"] is not None]
        answered = [r for r in signed if r["answered"]]
        others = Counter(r["top"] for r in answered if not r["top_same"])
        out[name] = {"queries": len(mine), "empty_signature": len(mine) - len(signed),
                     "answered": _rate(len(answered), len(signed)),
                     "top_same": _rate(sum(r["top_same"] for r in answered), len(answered)),
                     "shown_same": _rate(sum(r["same"] for r in answered), sum(r["shown"] for r in answered)),
                     "verdict_agrees": _rate(sum(r["agrees"] for r in answered), len(answered)),
                     "shown_right": _rate(sum(r["right"] for r in answered), sum(r["shown"] for r in answered)),
                     "top_other": dict(sorted(others.items()))}
    return out


def _show(rate):
    if not rate["n"]:
        return "n/a"
    return "%d/%d (%.1f%%, [%.1f, %.1f])" % (rate["hits"], rate["n"], 100 * rate["rate"], 100 * rate["low"],
                                             100 * rate["high"])


def markdown(summary, groups=GROUPS, library_first=LIBRARY_FIRST, query_first=QUERY_FIRST, flip=0.0, renamed=False):
    lines = ["| Scenario | Empty signature | Answered | Same scenario at the top | Same scenario in the list | "
             "Verdict agrees | Shown verdict right | Top match from another scenario |", "|---|---|---|---|---|---|---|---|"]
    for name, item in summary.items():
        other = ", ".join("%s %d" % pair for pair in item["top_other"].items()) or "none"
        lines.append("| %s | %d/%d | %s | %s | %s | %s | %s | %s |" % (
            name, item["empty_signature"], item["queries"], _show(item["answered"]), _show(item["top_same"]),
            _show(item["shown_same"]), _show(item["verdict_agrees"]), _show(item["shown_right"]), other))
    return "Library groups %d-%d, query groups %d-%d, wrong verdicts %d%%, query columns %s, version %s.\n\n%s\n" % (
        library_first, library_first + groups - 1, query_first, query_first + groups - 1, round(100 * flip),
        "renamed" if renamed else "as in the library", VERSION, "\n".join(lines))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--groups", type=int, default=GROUPS)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    settings = {"plain": (0.0, False), "wrong_verdicts": (FLIP, False), "renamed": (0.0, True)}
    runs = {key: summarise(run(args.groups, flip=flip, renamed=renamed)) for key, (flip, renamed) in settings.items()}
    if args.json:
        print(json.dumps(runs, indent=2))
    else:
        print("\n".join(markdown(runs[key], args.groups, flip=flip, renamed=renamed)
                        for key, (flip, renamed) in settings.items()))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
