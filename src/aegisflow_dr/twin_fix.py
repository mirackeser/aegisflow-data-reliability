# SPDX-License-Identifier: Apache-2.0
"""How much to correct, asked of the other sensors (``aegisflow_dr.twin``).

``sensor_team.corrections`` takes the size of an offset from the sensor's own level: after minus before. When the
process moves at the same time, that movement lands in the correction, and when it moves all the time no flat step is
seen and nothing is proposed. The *gap* (measured minus what the related sensors lead one to expect) leaves the
movement out. ``refine`` looks at the proposals again:

- **The twin singles out this one sensor, and its own explanation is a calibration offset.** The step is looked for in
  the gap, with the rules of ``segments`` (strong, a step, flat sides). The gap must not follow the level after the
  step (a slope of at most MAX_SLOPE), or the fault is a scale and not an offset. Then the size and the first record
  come from the gap (``basis`` "twin").
- **Any other offset proposal of a sensor with a twin.** The gap at the proposed records must show the same size within
  MAX_APART of it. Otherwise the two estimates disagree and a person decides (``estimates_differ``).
- Everything else stays as it was (``basis`` "level").

Both conditions of the first rule are needed. When two of three related sensors shift alike, the twin singles out the
healthy third one; that sensor has no explanation of its own, so nothing is proposed for it. A looser rule without the
singling out corrected 11 of 40 such files by a wrong amount and was dropped. Nothing is applied here.
"""
from . import segments, twin
from .baseline import build_baseline
from .relations import _round, _series, window_size
from .sensor_team import _numeric_columns, _table

VERSION = "twin-fix-v1"
MAX_SLOPE, MAX_APART, MIN_SIDE = 0.25, 0.25, 20


def _csv(gaps):
    return ("record,gap\n" + "".join("%d,%s\n" % (i, "" if g is None else "%.9g" % g) for i, g in enumerate(gaps))).encode()


def _mean(values):
    seen = [v for v in values if v is not None]
    return sum(seen) / len(seen) if len(seen) >= MIN_SIDE else None


def _follows(measured, gaps):
    """The slope of the gap on the expected value: 0 for an offset, the extra gain for a scale fault."""
    pairs = [(m - g, g) for m, g in zip(measured, gaps) if g is not None]
    n = len(pairs)
    mx, my = sum(x for x, _ in pairs) / n, sum(y for _, y in pairs) / n
    spread = sum((x - mx) ** 2 for x, _ in pairs)
    return sum((x - mx) * (y - my) for x, y in pairs) / spread if spread > 0 else 0.0


class Gaps:
    """The gaps of the new file and of the references, per sensor."""

    def __init__(self, references, payload):
        header, _, raw = _table(payload)
        raw_refs = [_table(r)[2] for r in references]
        names = [n for n in _numeric_columns(header, raw) if all(n in t for t in raw_refs)]
        self.tables = [{n: _series(t, n) for n in names} for t in raw_refs]
        self.names = [n for n in names if any(v is not None for t in self.tables for v in t[n])]
        self.table = {n: _series(raw, n) for n in self.names}
        self.related, self.ranges = twin._related(self.tables, self.names), twin._ranges(self.tables, self.names)
        self.size = window_size(max(len(next(iter(t.values()), ())) for t in raw_refs))

    def of(self, column):
        """(gaps of the new file, gaps of each reference), or None without a twin."""
        if column not in self.names:
            return None
        model = twin._learn(self.tables, column, self.related, self.size)
        if "model" not in model:
            return None
        return twin._gaps(model, self.table, self.ranges), [twin._gaps(model, t, self.ranges) for t in self.tables]

    def step(self, column):
        """{"value", "from_record"} of a clean offset step in the gap, or None."""
        found = self.of(column)
        if found is None:
            return None
        gaps, references = found[0], [_csv(g) for g in found[1]]
        described = segments.describe(build_baseline(references), _csv(gaps), references)
        change = next((c["change"] for c in described["columns"] if c["column"] == "gap"), None)
        if not change or change["evidence"] != "strong" or change["shape"] != "step" or not change["flat_sides"]:
            return None
        first = change["record"] - 1
        if abs(_follows(self.table[column][first:], gaps[first:])) > MAX_SLOPE:
            return None
        return {"value": _round(change["mean_shift"], 6), "from_record": change["record"]}

    def size_at(self, column, first):
        """The size the gap shows from record ``first`` on, against the records before it."""
        found = self.of(column)
        if found is None:
            return None
        after, before = _mean(found[0][first - 1:]), _mean(found[0][:first - 1]) if first > 1 else 0.0
        return None if after is None or before is None else after - before


def refine(found, investigation, references, payload, twins):
    """``found`` (``sensor_team.corrections``) after asking the twin; see the module text for the rules."""
    offsets = {h["column"] for h in investigation["hypotheses"]
               if h["status"] == "supported" and h["mechanism"] == "calibration_offset"}
    odd = twins["isolated"] if twins else None
    asked = [c for c in found["corrections"] if c["operation"] == "subtract"]
    corrections, manual = [{**c, "basis": "level"} for c in found["corrections"]], list(found["manual"])
    if not references or not twins or not (asked or odd in offsets):
        return {"corrections": corrections, "manual": manual}
    gaps = Gaps(references, payload)
    step = gaps.step(odd) if odd in offsets else None
    if step:
        def mine(item):
            return item["column"] == odd and item["mechanism"] == "calibration_offset"
        corrections = [c for c in corrections if not mine(c)]
        manual = [m for m in manual if not mine(m)]
        corrections.append({"column": odd, "mechanism": "calibration_offset", "operation": "subtract", **step, "basis": "twin"})
    out = []
    for item in corrections:
        size = gaps.size_at(item["column"], item["from_record"]) if item["operation"] == "subtract" and item["basis"] == "level" else None
        if size is not None and abs(size - item["value"]) > MAX_APART * abs(item["value"]):
            manual.append({"column": item["column"], "mechanism": item["mechanism"], "reason": "estimates_differ"})
        else:
            out.append(item)
    return {"corrections": out, "manual": manual}
