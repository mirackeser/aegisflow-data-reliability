# SPDX-License-Identifier: Apache-2.0
"""What the local model adds, measured on the recorded agent corpus (protocol 2, 40 groups x 14 scenarios).

Every case runs twice through the 36 roles:

* **model on**: the model roles get the recorded answers of ``qwen3:4b`` (``agents-llm-recording-v2.json``), replayed
  by the SHA-256 of each exact request, as in ``docs/evaluation/agents-v2.md``;
* **model off**: every model call fails as an unreachable model would (MODEL_UNAVAILABLE).

The tool then reports:

1. whether the rule-based part is the same with and without the model: the claims of the specialists and of the
   deterministic loop (A24), and the Judge's verdicts on them; and which other roles' accepted claims differ (an
   approval request exists only when the model's remediation plan does);
2. what the Judge did with the model's claims: kept as advisory or rejected, by reason (model output is never accepted
   as a finding);
3. where the model's first suggestion (A23) agrees with the injected scenario, split by what the deterministic loop
   said on the same case: the loop alone supported the injected mechanism, or it did not (several, other or none);
4. on the clean and unmodelled scenarios, how often the model and the loop name a catalog mechanism that is not there.

Agreement with the user's decisions is not measured: the corpus has injected labels, not decisions by people.

    PYTHONPATH=src python3 tools/model_contribution.py [--json]
"""
import argparse
import json
import sys

from aegisflow_dr.agents import agents_eval as ae
from aegisflow_dr.agents.llm import LocalModel
from aegisflow_dr.check_evaluation import wilson
from aegisflow_dr import hypotheses

MODELLED = [name for name in ae.SCENARIOS if ae.truth_of(name) is not None]
UNMODELLED = [name for name in ae.SCENARIOS if ae.truth_of(name) is None]
RULE_ROLES = frozenset(ae.SPECIALISTS) | {"A24"}


class ModelOff(Exception):
    """Raised by the model-off transport: the runtime records it as MODEL_UNAVAILABLE."""


def _off(url, body, timeout):
    raise ModelOff("model off")


def rule_part(record):
    """The rule-based part of a run record: specialist and loop claims and the Judge's verdicts on them."""
    return {"claims": {a["agent_id"]: [a["result"]["status"], a["result"]["claims"]]
                       for a in record["agents"] if a["agent_id"] in RULE_ROLES},
            "verdicts": sorted(json.dumps(v, sort_keys=True) for v in record["judge"]["verdicts"]
                               if v["agent"] in RULE_ROLES)}


def accepted_elsewhere(on, off):
    """Roles outside the rule-based part whose accepted claims differ between the two runs."""
    def accepted(record):
        return {json.dumps(v, sort_keys=True): v["agent"] for v in record["judge"]["verdicts"]
                if v["verdict"] == "accepted" and v["agent"] not in RULE_ROLES}

    a, b = accepted(on), accepted(off)
    return sorted({a[k] for k in a.keys() - b.keys()} | {b[k] for k in b.keys() - a.keys()})


def model_verdicts(record):
    """The Judge's verdicts on claims of the model roles: [(agent, verdict, reason)]."""
    return [(v["agent"], v["verdict"], v.get("reason")) for v in record["judge"]["verdicts"]
            if v["agent"] in ae.LLM_AGENTS]


def run(recording, splits=ae.SPLITS, groups=None):
    protocol = ae.PROTOCOLS[ae.check_recording(recording)["version"]]
    replay, rows = ae.ReplayModel(recording), []
    for group, split, name, base, current, as_of in ae.cases(splits, ae.SCENARIOS, groups, protocol):
        identifier = ae.case_id(group, name)
        clock = ae.VirtualClock()
        on = ae.run_one(group, name, base, current, as_of, replay.model(identifier, clock, []), clock,
                        protocol.prompt_version)
        clock = ae.VirtualClock()
        off = ae.run_one(group, name, base, current, as_of, LocalModel(model=recording["model"], transport=_off), clock,
                         protocol.prompt_version)
        loop = hypotheses.investigate(base, current, as_of=as_of)
        results = {a["agent_id"]: a["result"] for a in on["agents"]}
        rows.append({"split": split, "scenario": name, "same_rules": rule_part(on) == rule_part(off),
                     "accepted_differs": accepted_elsewhere(on, off),
                     "status_on": on["status"], "status_off": off["status"],
                     "a23": ae._suggested(results["A23"]),
                     "supported": sorted({h["mechanism"] for h in loop["hypotheses"] if h["status"] == "supported"}),
                     "verdicts": model_verdicts(on)})
    return rows


def _rate(k, n):
    if not n:
        return {"k": k, "n": n, "low": None, "high": None}
    lo, hi = wilson(k, n)
    return {"k": k, "n": n, "low": round(lo, 4), "high": round(hi, 4)}


def summarise(rows):
    out = {"cases": len(rows), "same_rules": _rate(sum(r["same_rules"] for r in rows), len(rows)),
           "status_off": {}, "judge": {}, "a23": {}, "unmodelled": {}}
    out["accepted_differs"] = {}
    for r in rows:
        for agent in r["accepted_differs"]:
            out["accepted_differs"][agent] = out["accepted_differs"].get(agent, 0) + 1
        out["status_off"][r["status_off"]] = out["status_off"].get(r["status_off"], 0) + 1
        for agent, verdict, reason in r["verdicts"]:
            slot = out["judge"].setdefault(agent, {"advisory": 0, "rejected": 0, "accepted": 0, "reasons": {}})
            slot[verdict] = slot.get(verdict, 0) + 1
            if verdict == "rejected":
                slot["reasons"][reason] = slot["reasons"].get(reason, 0) + 1
    for split in sorted({r["split"] for r in rows}) + ["all"]:
        mine = [r for r in rows if split in ("all", r["split"])]
        modelled = [r for r in mine if r["scenario"] in MODELLED]
        sole = [r for r in modelled if r["supported"] == [ae.truth_of(r["scenario"])]]
        other = [r for r in modelled if r not in sole]
        top = lambda r: bool(r["a23"]) and r["a23"][0] == ae.truth_of(r["scenario"])
        out["a23"][split] = {
            "loop_sole": _rate(len(sole), len(modelled)),
            "a23_top1_when_loop_sole": _rate(sum(map(top, sole)), len(sole)),
            "a23_top1_when_loop_not_sole": _rate(sum(map(top, other)), len(other)),
            "loop_not_sole_by_scenario": {name: sum(r["scenario"] == name for r in other) for name in MODELLED
                                          if any(r["scenario"] == name for r in other)}}
        unmodelled = [r for r in mine if r["scenario"] in UNMODELLED]
        wrong = lambda names: any(m != "genuine_change" for m in names or [])
        out["unmodelled"][split] = {
            "a23_misattributed": _rate(sum(wrong(r["a23"]) for r in unmodelled), len(unmodelled)),
            "loop_misattributed": _rate(sum(wrong(r["supported"]) for r in unmodelled), len(unmodelled))}
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", action="store_true", help="print the summary as JSON")
    args = parser.parse_args(argv)
    recording = ae.load_recording(ae.PROTOCOLS["2"].recording)
    summary = summarise(run(recording))
    print(json.dumps(summary, indent=1, ensure_ascii=False) if args.json else json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
