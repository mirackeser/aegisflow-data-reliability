# SPDX-License-Identifier: Apache-2.0
"""How much the reference files already differ from each other, beside every distribution shift.

``baseline.compare`` flags a ``distribution_shift`` when the population stability index (PSI) of a sensor against the
pooled references is above a fixed 0.25. That threshold assumes independent readings. A sensor that wanders slowly
gives another distribution in every healthy file, so its references may be just as far from each other.

For each ``distribution_shift`` finding, every reference file is compared, by the same PSI rule, with a baseline of the
*other* reference files. The largest of these values is the ceiling. The status is

- ``within_references``: the new file's PSI is at most ``REFERENCE_MARGIN`` times the ceiling (the margin that
  ``segments`` uses for change points and drifts): the references differ from each other about as much;
- ``above_references``: it is larger than that;
- ``too_few_references``: fewer than ``MIN_REFERENCES`` reference files with enough values, so there is no ceiling.

The finding of the fixed comparison is not removed or changed. A real fault of about the size of the references' own
variation also reads ``within_references``: the status says that these references cannot tell the two apart, not that
the sensor is healthy. Few references give an uncertain ceiling.
"""
from .baseline import MIN_VALUES, _numeric_entry, _psi_raw, bin_counts
from .pipeline import InputRejected
from .profiling import read_table
from .segments import REFERENCE_MARGIN, _series

VERSION = "variation-v1"
MIN_REFERENCES = 3
STATUSES = ("within_references", "above_references", "too_few_references")
STATEMENT = ("How far each reference file is from the other reference files, by the same rule as the finding. "
             "It does not say that the sensor is healthy.")


def _between(files):
    """The PSI of each file's values against a baseline of the other files' values."""
    out = []
    for i, values in enumerate(files):
        entry = _numeric_entry([v for j, other in enumerate(files) if j != i for v in other])
        out.append(_psi_raw(entry["counts"], bin_counts(entry["edges"], values)))
    return out


def describe(references, comparison):
    """The references' own variation for every ``distribution_shift`` finding of ``comparison``
    (``baseline.compare`` of the new file with the baseline built from ``references``)."""
    if not references:
        raise InputRejected("The variation between references needs the reference files")
    tables, items = [read_table(raw) for raw in references], []
    for finding in comparison["findings"]:
        if finding["check"] != "distribution_shift":
            continue
        column, value = finding["column"], finding["detail"]["psi"]
        files = [[v for _, v in _series(header, rows, column, None)[0]] for header, rows in tables if column in header]
        files = [values for values in files if len(values) >= MIN_VALUES]
        item = {"column": column, "psi": value, "between": [], "ceiling": None, "status": "too_few_references"}
        if len(files) >= MIN_REFERENCES:
            between = _between(files)
            item.update(between=[round(v, 6) for v in between], ceiling=round(max(between), 6),
                        status="within_references" if value <= REFERENCE_MARGIN * max(between) else "above_references")
        items.append(item)
    return {"version": VERSION, "statement": STATEMENT, "margin": REFERENCE_MARGIN, "min_references": MIN_REFERENCES,
            "items": items}


def usual(described, evidence):
    """The sensors whose only evidence is a distribution shift within the references' own variation.

    ``evidence`` maps each sensor to the checks that named it (in-file checks, change points and drifts included)."""
    within = {item["column"] for item in described["items"] if item["status"] == "within_references"}
    return sorted(s for s in within if set(evidence.get(s, ())) <= {"distribution_shift"})
