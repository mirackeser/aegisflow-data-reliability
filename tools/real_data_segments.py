# SPDX-License-Identifier: Apache-2.0
"""Change point evidence (A20) and the A30 correction rule on real sensor data: UCI Air Quality (dataset 360),
downloaded by the user and never committed.

As in tools/real_data_fault_trial.cjs, the year is cut into two-week windows and each window is checked against the
one before it (the reference). Two parts:

* **unmodified**: how often A20 reports strong, uncertain or within-reference evidence on the windows as they are.
  There are no labels: a real change of the air is not a fault, so this is a firing rate, not a false-alarm rate, and
  no precision is computed;
* **planted offsets**: per window and sensor, ``SIZE`` reference standard deviations are added from the middle record
  on. The planted part is known exactly, so the located start, the A30 decision and the estimate's error against the
  planted size are measured. The window's own changes stay in the data and can disturb both.

Both parts also say what the same rule proposes after it asked the twin for the size (``aegisflow_dr.twin_fix``), what the correction rule proposes, and for which of these sensors the twin still agrees with the
others, so that A30 leaves them to a person (docs/evaluation/reference-variation.md).

    PYTHONPATH=src python3 tools/real_data_segments.py <AirQualityUCI.csv> > real-segments.json
"""
import csv
from concurrent.futures import ProcessPoolExecutor
import io
import json
import sys
from statistics import pstdev

from aegisflow_dr import sensor_team as S
from aegisflow_dr.baseline import build_baseline
from aegisflow_dr.hypotheses import investigate
from aegisflow_dr.profiling import profile_csv
from aegisflow_dr.segments import VERSION, describe
from aegisflow_dr.twin import describe as describe_twin
from aegisflow_dr.twin_fix import refine

NAMES = ["CO_GT", "S1_CO", "NMHC_GT", "C6H6_GT", "S2_NMHC", "NOx_GT", "S3_NOx", "NO2_GT", "S4_NO2", "S5_O3", "T_C",
         "RH_pct", "AH"]
WINDOW, SIZE = 14 * 24, 2.0


def load(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f.read().splitlines()[1:]:
            c = line.split(";")
            if not c[0]:
                continue
            d, m, y = c[0].split("/")
            values = []
            for v in c[2:15]:
                x = v.replace(",", ".")
                values.append("" if x == "" or float(x) == -200 else x)
            rows.append(["%s-%s-%sT%s" % (y, m, d, c[1].replace(".", ":"))] + values)
    return rows


def table(rows):
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["ts"] + NAMES)
    w.writerows(rows)
    return out.getvalue().encode()


def only(baseline, column):
    return {**baseline, "numeric": {column: baseline["numeric"][column]}}


def agreeing(twins):
    """The sensors that still read what the others lead one to expect."""
    return {s["sensor"] for s in twins["sensors"] if s["status"] == "agrees"}


def pair(k, ref_rows, cur_rows):
    """(evidence on the window as it is, on each planted offset, the corrections proposed without any planting)."""
    unmodified, planted, proposals = [], [], []
    reference, current = table(ref_rows), table(cur_rows)
    baseline = build_baseline([reference])
    found = describe(baseline, current, [reference])
    for item in found["columns"]:
        unmodified.append({"pair": k, "column": item["column"], "period_check": item["period_check"],
                           "change": item["change"]["evidence"] if item["change"] else None,
                           "drift": item["drift"]["evidence"]})
    twins, record = describe_twin([reference], current), investigate(baseline, current)
    fix = S.corrections(record, baseline, profile_csv(current), found)
    asked = refine(fix, record, [reference], current, twins)
    for c in fix["corrections"]:
        proposals.append({"pair": k, "column": c["column"], "operation": c["operation"],
                          "agrees": c["column"] in agreeing(twins)})
    refined = [{"pair": k, "column": c["column"], "operation": c["operation"], "basis": c["basis"],
                "agrees": c["column"] in agreeing(twins)} for c in asked["corrections"]]
    for j, column in enumerate(NAMES, start=1):
        if column not in baseline["numeric"] or not baseline["numeric"][column]["sd"]:
            continue
        sd, mid = baseline["numeric"][column]["sd"], len(cur_rows) // 2
        values = [float(r[j]) for r in cur_rows[mid:] if r[j] != ""]
        if len(values) < 20:
            continue
        faulty = [r[:j] + ([("%.3f" % (float(r[j]) + SIZE * sd)) if r[j] != "" else ""] if i >= mid else [r[j]])
                  + r[j + 1:] for i, r in enumerate(cur_rows)]
        payload = table(faulty)
        evidence = describe(only(baseline, column), payload, [reference])
        item = next((c for c in evidence["columns"] if c["column"] == column), None)
        change = item["change"] if item else None
        record, twins = investigate(baseline, payload), describe_twin([reference], payload)
        fix = S.corrections(record, baseline, profile_csv(payload), evidence)
        mine = [c for c in fix["corrections"] if c["column"] == column]
        asked = refine(fix, record, [reference], payload, twins)
        now = [c for c in asked["corrections"] if c["column"] == column]
        planted.append({
            "pair": k, "column": column, "planted": round(SIZE * sd, 4), "start": mid + 1,
            "evidence": change["evidence"] if change else None, "shape": change["shape"] if change else None,
            "flat_sides": change.get("flat_sides") if change else None,
            "located": change["record"] if change else None,
            "period_check": item["period_check"] if item else None,
            "automatic": bool(mine), "agrees": bool(mine) and column in agreeing(twins),
            "refined": {f: now[0][f] for f in ("value", "from_record", "operation", "basis")} if now else None,
            "others": sum(c["column"] != column for c in asked["corrections"]),
            "manual": [m["reason"] for m in fix["manual"] if m["column"] == column],
            "value": mine[0]["value"] if mine else None, "from_record": mine[0]["from_record"] if mine else None,
            "operation": mine[0]["operation"] if mine else None,
            "after_sd_ratio": round(pstdev(values) / sd, 3)})
    return unmodified, planted, proposals, refined


def main(path):
    rows = load(path)
    windows = [rows[i:i + WINDOW] for i in range(0, len(rows) - WINDOW + 1, WINDOW)]
    with ProcessPoolExecutor(8) as pool:
        parts = list(pool.map(pair, range(1, len(windows)), windows, windows[1:]))
    unmodified, planted, proposals, refined = ([x for part in parts for x in part[i]] for i in range(4))
    print(json.dumps({"version": "real-data-segments-v3", "segments_version": VERSION, "window": WINDOW,
                      "size_sd": SIZE, "pairs": len(windows) - 1, "unmodified": unmodified, "planted": planted,
                      "unmodified_proposals": proposals, "unmodified_refined": refined}))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: PYTHONPATH=src python3 tools/real_data_segments.py <AirQualityUCI.csv>")
    main(sys.argv[1])
