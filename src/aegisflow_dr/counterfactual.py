# SPDX-License-Identifier: Apache-2.0
"""What the distribution check would say without part of the new file (counterfactual evidence).

``baseline.compare`` flags a ``distribution_shift`` when the population stability index (PSI) of a sensor's values
against the baseline's decile bins is above ``PSI_SHIFT``. It does not say whether the whole file differs or only a
part of it. This module answers with the check's own rule, on parts of the file.

For each ``distribution_shift`` finding, the change point of the same sensor (``segments.describe``, strong evidence
only) splits the sensor's values, in the same order the change point used, into the part *before* the split and the
part *from* the split on. The PSI rule (the same bins, smoothing, threshold and at least ``MIN_VALUES`` values) is
applied to each part alone:

- ``from_split``: the part before passes and the part from the split on does not. Without the records from the split
  on, the check would pass: the shift comes from them;
- ``until_split``: the part before does not pass and the part from the split on does;
- ``throughout``: neither part passes: the whole file differs from the reference, not only one part;
- ``neither_part``: both parts pass on their own; only the file as a whole is over the threshold;
- ``short_part``: a part has fewer than ``MIN_VALUES`` values, so the rule is not applied to it;
- ``no_change_point``: the sensor has no strong change point, so there is nothing to split by.

This is a counterfactual on the data, not on the process: it says what the check finds without some records. It does
not say what the sensor would have measured, and it does not determine a cause. No threshold of its own.
"""
from .baseline import MIN_VALUES, PSI_SHIFT, _psi_raw, bin_counts, load_baseline
from .profiling import read_table
from .segments import _series

VERSION = "counterfactual-v1"
OUTCOMES = ("from_split", "until_split", "throughout", "neither_part", "short_part", "no_change_point")
STATEMENT = ("What the distribution check finds on parts of the new file, split at the sensor's change point. "
             "A counterfactual on the data, not on the process; not a cause.")


def _part(entry, values):
    if len(values) < MIN_VALUES:
        return {"values": len(values), "psi": None, "passes": None}
    raw = _psi_raw(entry["counts"], bin_counts(entry["edges"], values))
    return {"values": len(values), "psi": round(raw, 6), "passes": raw <= PSI_SHIFT}


def _outcome(before, after):
    if before["passes"] is None or after["passes"] is None:
        return "short_part"
    if before["passes"]:
        return "neither_part" if after["passes"] else "from_split"
    return "until_split" if after["passes"] else "throughout"


def explain(baseline, payload, comparison, described):
    """Counterfactual evidence for every ``distribution_shift`` finding of ``comparison``.

    ``comparison`` is ``baseline.compare(baseline, payload)`` and ``described`` is ``segments.describe`` of the same
    file and baseline."""
    base = load_baseline(baseline)
    header, rows = read_table(payload)
    changes = {item["column"]: item["change"] for item in described["columns"]}
    items = []
    for finding in comparison["findings"]:
        if finding["check"] != "distribution_shift":
            continue
        column = finding["column"]
        change = changes.get(column)
        item = {"column": column, "psi": finding["detail"]["psi"], "split_record": None, "split_timestamp": None,
                "before": None, "after": None}
        if not change or change["evidence"] != "strong":
            items.append({**item, "outcome": "no_change_point"})
            continue
        points = _series(header, rows, column, base["time_column"])[0]
        k = next(k for k, (i, _) in enumerate(points) if i + 1 == change["record"])
        entry = base["numeric"][column]
        before, after = _part(entry, [v for _, v in points[:k]]), _part(entry, [v for _, v in points[k:]])
        items.append({**item, "split_record": change["record"], "split_timestamp": change["timestamp"],
                      "before": before, "after": after, "outcome": _outcome(before, after)})
    return {"version": VERSION, "statement": STATEMENT, "threshold": PSI_SHIFT, "min_values": MIN_VALUES, "items": items}
