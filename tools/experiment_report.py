# SPDX-License-Identifier: Apache-2.0
"""Tables for docs/evaluation/segments.md from the outputs of tools/segment_experiment.cjs and
tools/correction_quality.py. Nothing is tuned here: it only counts.

A file is "positive" when a fault was planted in s1 and "negative" when s1 is healthy. Every method is scored on s1;
its firing on the untouched sensor s2 of every file is reported as a separate false-alarm rate.

    python3 tools/experiment_report.py <experiment.json> [correction.json]
"""
import json
import sys
from collections import Counter, defaultdict
from statistics import median

LEVEL = ("offset", "drift")


def _rate(a, b):
    return "-" if not b else "%.3f" % (a / b)


def confusion(cases, method):
    tp = sum(1 for c in cases if c["kind"] != "healthy" and c["hits"][method])
    fn = sum(1 for c in cases if c["kind"] != "healthy" and not c["hits"][method])
    fp = sum(1 for c in cases if c["kind"] == "healthy" and c["hits"][method])
    tn = sum(1 for c in cases if c["kind"] == "healthy" and not c["hits"][method])
    precision, recall = (tp / (tp + fp) if tp + fp else None), (tp / (tp + fn) if tp + fn else None)
    f1 = 2 * precision * recall / (precision + recall) if precision and recall else None
    other = sum(1 for c in cases if c["other"][method])
    return {"tp": tp, "fn": fn, "fp": fp, "tn": tn, "precision": precision, "recall": recall, "f1": f1,
            "fpr": fp / (fp + tn) if fp + tn else None, "s2_false_alarm": other / len(cases)}


def _f(x):
    return "-" if x is None else "%.3f" % x


def report(experiment, correction=None):
    cases, methods = experiment["cases"], experiment["methods"]
    out = ["### Set `%s` (seed %s, %d files)" % (experiment["set"], experiment["seed"], len(cases)), ""]
    out += ["| method | TP | FN | FP | TN | precision | recall | F1 | FPR | false alarm on untouched s2 |",
            "|---|---|---|---|---|---|---|---|---|---|"]
    for m in methods:
        r = confusion(cases, m)
        out.append("| %s | %d | %d | %d | %d | %s | %s | %s | %s | %s |" % (
            m, r["tp"], r["fn"], r["fp"], r["tn"], _f(r["precision"]), _f(r["recall"]), _f(r["f1"]), _f(r["fpr"]),
            _f(r["s2_false_alarm"])))
    kinds = list(dict.fromkeys(c["kind"] for c in cases))
    out += ["", "Files flagged, per kind (healthy: false alarms):", "",
            "| kind | n | " + " | ".join(methods) + " |", "|---|---|" + "---|" * len(methods)]
    for k in kinds:
        group = [c for c in cases if c["kind"] == k]
        out.append("| %s | %d | " % (k, len(group)) + " | ".join(str(sum(c["hits"][m] for c in group)) for m in methods) + " |")
    out += ["", "Change point evidence (s1) per kind: how often A20 reports a strong level change or drift, and the "
                "period check:", "", "| kind | n | strong change | strong drift | uncertain | period check |",
            "|---|---|---|---|---|---|"]
    for k in kinds:
        group = [c for c in cases if c["kind"] == k]
        checks = Counter(c["period_check"] for c in group)
        out.append("| %s | %d | %d | %d | %d | %s |" % (
            k, len(group), sum(c["change_evidence"] == "strong" for c in group), sum(c["drift"] == "strong" for c in group),
            sum("uncertain" in (c["change_evidence"], c["drift"]) for c in group),
            ", ".join("%s %d" % kv for kv in sorted(checks.items(), key=lambda kv: str(kv[0])))))
    offsets = [c for c in cases if c["kind"] == "offset"]
    if offsets:
        located = [c for c in offsets if c["located"] is not None]
        errors = [c["located"] - c["start"] for c in located]
        out += ["", "Offsets, located start against the planted start (records; positive = later):", "",
                "| offsets | located | median signed error | median absolute | within 2 | within 10 | largest |",
                "|---|---|---|---|---|---|---|",
                "| %d | %d | %s | %s | %d | %d | %s |" % (
                    len(offsets), len(located), median(errors) if errors else "-",
                    median(abs(e) for e in errors) if errors else "-", sum(abs(e) <= 2 for e in errors),
                    sum(abs(e) <= 10 for e in errors), max((abs(e) for e in errors), default="-"))]
        for c in offsets:
            c["cycle_period"] = c["period"] if c["cycle"] else "none"
        for field in ("size", "noise", "start", "cycle_period"):
            values = sorted({c[field] for c in offsets}, key=lambda v: (isinstance(v, str), str(v) if isinstance(v, str) else v))
            out += ["", "Offsets flagged by %s:" % field, "", "| %s | n | " % field + " | ".join(methods) + " |",
                    "|---|---|" + "---|" * len(methods)]
            for v in values:
                group = [c for c in offsets if c[field] == v]
                out.append("| %s | %d | " % (v, len(group)) + " | ".join(str(sum(c["hits"][m] for c in group)) for m in methods) + " |")
    if correction:
        out += ["", correction_report(correction, experiment)]
    return "\n".join(out)


def correction_report(correction, experiment):
    cases = correction["cases"]
    kinds = list(dict.fromkeys(c["kind"] for c in cases))
    out = ["Correction (A30 proposal, A31 trial on a copy), on s1:", "",
           "| kind | n | corrected automatically | sent to a person (reason: count) |", "|---|---|---|---|"]
    for k in kinds:
        group = [c for c in cases if c["kind"] == k]
        reasons = Counter(m[1] for c in group for m in c["manual"])
        out.append("| %s | %d | %d | %s |" % (k, len(group), sum(c["automatic"] for c in group),
                                              ", ".join("%s: %d" % kv for kv in sorted(reasons.items())) or "-"))
    fixed = [c for c in cases if c["kind"] == "offset" and c["automatic"] and c.get("value_error") is not None]
    if fixed:
        out += ["", "Planted offsets that were corrected: estimate against the planted size, and what is left "
                    "record by record against the file without the fault:", "",
                "| group | n | median abs value error | largest | median abs start error | largest | mean residual "
                "(median) | mean abs residual (median) |", "|---|---|---|---|---|---|---|---|"]
        groups = defaultdict(list)  # "period none": no cycle in the file
        for c in fixed:
            groups["all"].append(c)
            groups["period %s" % (c["period"] if c["cycle"] else "none")].append(c)
            groups["noise %s" % c["noise"]].append(c)
            groups["size %s" % c["size"]].append(c)
            groups["start %s" % c["start"]].append(c)
        for name, group in groups.items():
            out.append("| %s | %d | %.3f | %.3f | %s | %d | %.3f | %.3f |" % (
                name, len(group), median(abs(c["value_error"]) for c in group), max(abs(c["value_error"]) for c in group),
                median(abs(c["start_error"]) for c in group), max(abs(c["start_error"]) for c in group),
                median(c["residual_mean"] for c in group), median(c["residual_abs_mean"] for c in group)))
        worst = max(fixed, key=lambda c: abs(c["value_error"]))
        out += ["", "Largest error: planted %s from record %d (noise %s, period %s); estimated %s from record %d; "
                    "before %s, after %s." % (worst["size"], worst["start"] + 1, worst["noise"],
                                              worst["period"] if worst["cycle"] else "none", worst["value"],
                                              worst["from_record"], worst["before"], worst["after"])]
    auto = [c for c in cases if c["automatic"]]
    out += ["", "Integrity over %d automatic corrections: other sensor and time column unchanged in every copy: %s; "
                "records before the correction's start unchanged: %s; finding cleared in the trial: %d; still flagged: "
                "%d. File SHA-256 read from disk before and after the chain unchanged in all %d cases: %s; the trial's "
                "own before/after hash reports no change: %s." % (
                    len(auto), all(c["other_columns_unchanged"] for c in auto),
                    all(c["records_before_start_unchanged"] for c in auto), sum(bool(c["cleared"]) for c in auto),
                    sum(bool(c["still_flagged"]) for c in auto), len(cases),
                    all(c["file_sha256_unchanged"] for c in cases),
                    all(not c["sandbox_original_changed"] and c["sandbox_original_sha256_matches"] for c in auto))]
    return "\n".join(out)


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit("usage: python3 tools/experiment_report.py <experiment.json> [correction.json]")
    with open(sys.argv[1]) as f:
        experiment = json.load(f)
    correction = None
    if len(sys.argv) == 3:
        with open(sys.argv[2]) as f:
            correction = json.load(f)
    print(report(experiment, correction))
