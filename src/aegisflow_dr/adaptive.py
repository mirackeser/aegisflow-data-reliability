# SPDX-License-Identifier: Apache-2.0
"""A proposal to add a file to the reference set, after a person judged its difference to be expected.

When a person marks an analysis as a false alarm (the process really changed, nothing is wrong with the sensors), the
reference files no longer describe the plant. ``propose`` prepares a new reference set in one of two ways (``MODES``):
``add`` keeps the old files and adds the judged file at the end (the oldest file drops out above
``baseline.MAX_REFERENCES``), for a change that should count alongside what was there; ``restart`` makes the judged
file the whole new set, for a process that moved to a new operating point. Before anything is saved it reports three
things:

- *what moves*: per numeric column, how far the mean of the new set is from the mean of the old one, in old
  reference standard deviations. In ``add`` mode a move above ``MAX_MOVE_SD`` (1.0) blocks the proposal: with four or
  five files, it means the judged file alone sits about four standard deviations or more from the old files, more
  than a process change would bring in one file, and as much as a unit error or a broken sensor does. In ``restart``
  mode the whole set moves by design, so the move is reported but blocks nothing;
- *the file itself*: the in-file checks of ``profiling.profile_csv`` (flat lines, spikes, repeated rows and so on);
  a file with such a problem is not proposed, because a broken file would teach the reference a fault;
- *test faults*: copies of the judged file with fixed faults written into one column at a time (``PROBES``: values
  ten times larger from the middle of the file on, and every value raised by ``OFFSET_SD`` reference standard
  deviations). Each copy is compared with the *new* set. If the new set would not flag one of them on its column, the
  proposal is blocked: the update would hide a fault of that size.

The proposal is ``ready`` or ``blocked`` with its reasons. It is never applied here. The page saves it only when the
person asks, as a new named set beside the old one, which stays as it was.
"""
from __future__ import annotations

import csv
import hashlib
import io
import math

from .baseline import MAX_REFERENCES, build_baseline, compare
from .pipeline import InputRejected
from .profiling import profile_csv, read_table

VERSION = "reference-update-v1"
PROBES = ("unit_late", "offset")
OFFSET_SD = 1.5
MAX_MOVE_SD = 1.0
MODES = ("add", "restart")
REASONS = ("in_file_problems", "large_move", "probe_missed")
STATEMENT = ("A proposal for a new reference set. Nothing is saved or replaced unless the person saves it, as a new set; "
             "the old set stays as it was.")


def _write(header, rows):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return out.getvalue().encode()


def probe(header, rows, column, kind, sd):
    """The file with test fault ``kind`` written into ``column``; cells that are not finite numbers stay as they are."""
    index, start, out = header.index(column), len(rows) // 2, [list(row) for row in rows]
    for j, row in enumerate(out):
        try:
            value = float(row[index])
        except ValueError:
            continue
        if not math.isfinite(value):
            continue
        if kind == "unit_late":
            if j < start:
                continue
            value *= 10
        else:
            value += OFFSET_SD * sd
        row[index] = repr(round(value, 6))
    return _write(header, out)


def propose(references: list[bytes], candidate: bytes, *, mode="add", as_of=None) -> dict:
    """The proposal record for adding ``candidate`` to ``references`` (see the module docstring)."""
    if type(candidate) is not bytes or type(references) is not list or not all(type(r) is bytes for r in references):
        raise InputRejected("The reference files and the new file must be files")
    if mode not in MODES:
        raise InputRejected("The update mode must be one of: %s" % ", ".join(MODES))
    old = build_baseline(references)
    if mode == "restart":
        updated, dropped = [candidate], len(references)
    else:
        updated, dropped = (references + [candidate])[-MAX_REFERENCES:], max(0, len(references) + 1 - MAX_REFERENCES)
    new = build_baseline(updated)
    header, rows = read_table(candidate)
    in_file = [{"check": f["check"], "column": f.get("column"), "count": f.get("count")}
               for f in profile_csv(candidate)["findings"]]
    moves, probes = [], []
    for name, stats in new["numeric"].items():
        before = old["numeric"].get(name)
        shift = (round((stats["mean"] - before["mean"]) / before["sd"], 3)
                 if before and before["sd"] and stats["mean"] is not None and before["mean"] is not None else None)
        moves.append({"column": name, "old_mean": before and before["mean"], "new_mean": stats["mean"],
                      "shift_sd": shift})
        if not stats["sd"]:  # a constant column: no scale for the test faults
            continue
        for kind in PROBES:
            found = compare(new, probe(header, rows, name, kind, stats["sd"]), as_of=as_of)["findings"]
            probes.append({"column": name, "kind": kind, "caught": any(f.get("column") == name for f in found)})
    now = [{"check": f["check"], "column": f.get("column")} for f in compare(old, candidate, as_of=as_of)["findings"]]
    large = mode == "add" and any(m["shift_sd"] is not None and abs(m["shift_sd"]) > MAX_MOVE_SD for m in moves)
    reasons = [reason for reason, failed in zip(REASONS, (in_file, large, not all(p["caught"] for p in probes)))
               if failed]
    return {"version": VERSION, "statement": STATEMENT, "mode": mode, "status": "blocked" if reasons else "ready", "reasons": reasons,
            "candidate_sha256": hashlib.sha256(candidate).hexdigest(), "references": len(updated), "dropped": dropped,
            "offset_sd": OFFSET_SD, "max_move_sd": MAX_MOVE_SD, "findings_now": now, "in_file": in_file, "moves": moves, "probes": probes}
