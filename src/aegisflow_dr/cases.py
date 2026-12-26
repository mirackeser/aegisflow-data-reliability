# SPDX-License-Identifier: Apache-2.0
"""Earlier analyses a person has already judged, found by how much their findings resemble the current one.

The *signature* of a sensor analysis is the set of what the deterministic engine found: one token per failing check of
the baseline comparison (``check:<check>@<column>``, ``*`` for a file-level check) and one per candidate mechanism the
hypothesis loop supported (``mechanism:<mechanism>@<column>``). Two signatures are compared by their Jaccard overlap
(shared tokens over all tokens), as ``similar`` compares workbench runs. Only analyses that carry a person's verdict
(a real problem, a false alarm, still being checked) are searched, because the point is to show what a person decided
on a result like this one.

What this is not: it is not a learned model, not a probability that the current analysis is a real problem, and not a
decision. A past verdict is shown next to the current result with its file, its date and its note; it never changes
the verdict of the current analysis, never fills in the person's verdict and never starts or approves a correction.
"""
from __future__ import annotations

import re

VERSION = "cases-v1"
MIN_SCORE = 0.5
LIMIT = 3
MAX_TOKENS = 120
VERDICTS = ("confirmed", "false_alarm", "checking")
TOKEN = re.compile(r"(check|mechanism):[a-z_]{1,40}@[^<>\x00-\x1f\x7f]{1,120}")
STATEMENT = ("Earlier analyses a person judged, with findings like these. Shown for reference: they do not decide this "
             "analysis and no correction follows from them.")


def signature(comparison: dict, investigation: dict | None) -> list[str]:
    """Sorted tokens of what the comparison flagged and what the hypothesis loop supported."""
    tokens = {"check:%s@%s" % (f["check"], f.get("column") or "*") for f in comparison.get("findings", [])}
    for item in (investigation or {}).get("hypotheses", []):
        if item["status"] == "supported":
            tokens.add("mechanism:%s@%s" % (item["mechanism"], item.get("column") or "*"))
    return sorted(t for t in tokens if TOKEN.fullmatch(t))[:MAX_TOKENS]


def valid_signature(value) -> bool:
    """A stored signature: a list of distinct well-formed tokens, at most ``MAX_TOKENS``."""
    return (type(value) is list and len(value) <= MAX_TOKENS and len(set(value)) == len(value)
            and all(type(t) is str and TOKEN.fullmatch(t) for t in value))


def recall(own: list[str], library: list[dict], *, exclude: str | None = None) -> dict:
    """The judged analyses of ``library`` whose signature overlaps ``own`` by at least ``MIN_SCORE``.

    ``library`` items have ``id``, ``saved_at``, ``file``, ``signature``, ``verdict`` and ``note``; ``exclude`` skips one
    id (the analysis itself, once saved). An empty signature matches nothing: "nothing found" is not a case to recall.
    The best ``LIMIT`` matches are returned, highest overlap first, then newest; ``tally`` counts the verdicts of all
    matches, not only the ones returned.
    """
    mine, matches = set(own), []
    searched = [item for item in library if item["id"] != exclude and item["verdict"] in VERDICTS]
    if mine:
        for item in searched:
            other = set(item["signature"])
            if not other:
                continue
            score = len(mine & other) / len(mine | other)
            if score >= MIN_SCORE:
                matches.append({"id": item["id"], "saved_at": item["saved_at"], "file": item["file"],
                                "score": round(score, 2), "verdict": item["verdict"], "note": item["note"],
                                "shared": sorted(mine & other), "only_here": sorted(mine - other),
                                "only_there": sorted(other - mine)})
    matches.sort(key=lambda m: m["saved_at"], reverse=True)
    matches.sort(key=lambda m: -m["score"])
    tally = {verdict: sum(m["verdict"] == verdict for m in matches) for verdict in VERDICTS}
    return {"version": VERSION, "statement": STATEMENT, "min_score": MIN_SCORE, "signature": sorted(mine),
            "searched": len(searched), "found": len(matches), "tally": tally, "matches": matches[:LIMIT]}
