# SPDX-License-Identifier: Apache-2.0
"""How good the A30 correction is, on the files of tools/segment_experiment.cjs (synthetic, labels known).

For every case it runs the sensor chain without the agents' transport: the hypotheses (A24), the change point
evidence (A20, ``segments.describe``), the correction rule (A30, ``sensor_team.corrections``) and the trial on a copy
(A31, ``sensor_team.sandbox``). It reports:

* whether a correction was proposed automatically or sent to a person (and why);
* for planted offsets: the estimated against the planted size, the start against the planted start, and the error left
  after the correction, record by record, against the file without the fault;
* mean, standard deviation, median and difference from the reference mean of the corrected sensor before and after;
* that the other sensor, the time column and the records before the correction's start are unchanged in the copy;
* the SHA-256 of the new file on disk before and after the whole chain (read from the file each time).

    PYTHONPATH=src python3 tools/correction_quality.py <folder> <experiment.json> > quality.json
"""
import csv
import hashlib
import io
import json
import sys
from pathlib import Path
from statistics import fmean, median, pstdev

from aegisflow_dr import sensor_team as S
from aegisflow_dr.baseline import build_baseline
from aegisflow_dr.hypotheses import investigate
from aegisflow_dr.profiling import profile_csv
from aegisflow_dr.segments import describe

COLUMN = "s1"


def _table(payload):
    rows = list(csv.reader(io.StringIO(payload.decode("utf-8"))))
    return rows[0], rows[1:]


def _values(rows, j):
    return [float(r[j]) for r in rows if r[j] != ""]


def _stats(values, reference_mean):
    return {"mean": round(fmean(values), 4), "sd": round(pstdev(values), 4), "median": round(median(values), 4),
            "mean_minus_reference": round(fmean(values) - reference_mean, 4)}


def case(folder, label):
    ref_path, cur_path = Path(folder) / (label["id"] + ".ref.csv"), Path(folder) / (label["id"] + ".cur.csv")
    reference, current = ref_path.read_bytes(), cur_path.read_bytes()
    sha_before = hashlib.sha256(cur_path.read_bytes()).hexdigest()
    baseline = build_baseline([reference])
    record = investigate(baseline, current)
    evidence = describe(baseline, current, [reference])
    fix = S.corrections(record, baseline, profile_csv(current), evidence)
    mine = [c for c in fix["corrections"] if c["column"] == COLUMN]
    out = {"id": label["id"], "kind": label["kind"], "noise": label["noise"], "cycle": label["cycle"],
           "period": label.get("period"), "start": label["start"], "size": label["size"],
           "automatic": bool(mine), "corrections": len(fix["corrections"]),
           "manual": [[m["mechanism"], m["reason"]] for m in fix["manual"] if m["column"] == COLUMN]}
    if mine:
        item = mine[0]
        header, rows = _table(current)
        j = header.index(COLUMN)
        fixed_header, fixed = _table(S._apply(current, [item]))
        ref_mean = baseline["numeric"][COLUMN]["mean"]
        first = item["from_record"] - 1
        others_same = all(a[:j] + a[j + 1:] == b[:j] + b[j + 1:] for a, b in zip(rows, fixed)) and fixed_header == header
        before_same = all(a[j] == b[j] for a, b in zip(rows[:first], fixed[:first]))
        out.update({"operation": item["operation"], "value": item["value"], "from_record": item["from_record"],
                    "before": _stats(_values(rows, j), ref_mean), "after": _stats(_values(fixed, j), ref_mean),
                    "other_columns_unchanged": others_same, "records_before_start_unchanged": before_same})
        if label["kind"] == "offset":
            clean = [float(r[j]) - (label["size"] if i >= label["start"] else 0.0) for i, r in enumerate(rows) if r[j] != ""]
            left = [float(b[j]) - c for b, c in zip(fixed, clean)]
            out.update({"value_error": round(item["value"] - label["size"], 4) if item["operation"] == "subtract" else None,
                        "start_error": item["from_record"] - 1 - label["start"],
                        "residual_mean": round(fmean(left), 4), "residual_abs_mean": round(fmean(abs(x) for x in left), 4)})
        trial = S.sandbox(baseline, current, [item])
        out.update({"cleared": trial["cleared"], "still_flagged": trial["still_flagged"],
                    "sandbox_original_changed": trial["original_changed"],
                    "sandbox_original_sha256_matches": trial["original_sha256"] == sha_before})
    out["file_sha256_unchanged"] = hashlib.sha256(cur_path.read_bytes()).hexdigest() == sha_before
    return out


def main(folder, experiment):
    labels = json.loads(Path(experiment).read_text())
    cases = [case(folder, label) for label in labels["cases"]]
    print(json.dumps({"version": "correction-quality-v1", "set": labels["set"], "seed": labels["seed"],
                      "column": COLUMN, "cases": cases}))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: PYTHONPATH=src python3 tools/correction_quality.py <folder> <experiment.json>")
    main(*sys.argv[1:])
