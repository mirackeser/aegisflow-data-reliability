# SPDX-License-Identifier: Apache-2.0
"""Measurement of ``relations.attribute``: is a broken relation put down to the right cause?

The files come from the relation benchmark's generator (``relations_eval``): ``temp_c`` is a wave plus noise,
``pressure_kpa`` follows temp, ``flow_lpm`` is unrelated noise; one reference file and new files of 400 records per
group. Variants that break the temp-pressure relation, each with the sensor whose series was changed:

- ``decouple_all`` and ``decouple_late`` of the relation benchmark: pressure follows another temperature path, temp is
  unchanged, so the changed sensor is pressure; no catalog mechanism describes this;
- ``lag_8`` and ``lag_20``: the time alignment of the two sensors changed; neither sensor is the changed one;
- from a seeded record between 101 and 300, ``noise_pressure`` adds Gaussian noise of sd 4 to pressure,
  ``noise_temp`` adds noise of sd 2 to temp and ``unit_pressure`` multiplies pressure by 10.

Per scored file: *points to the changed sensor* — the sensors the attribution names (with a supported mechanism or a
single-sensor finding) are exactly the changed sensor (none for a lag); *wrong blame* — a supported mechanism on a
sensor that was not changed, or any supported mechanism for a decoupling or a lag (no catalog mechanism describes
them). An earlier scoring expected status ``between`` for every relation fault; a five-group trial showed that the
change point check rightly marks pressure in a decoupling, so the scoring was replaced before the measurement.

Per file the page's evidence is computed as the workbench does it: the window relations, the hypothesis loop against
a baseline of the reference file, and the strong change and drift evidence. Only files where the window check names
the temp-pressure break are scored. ``attribute`` has no threshold of its own; nothing was tuned here. Scope: generated
series, fault kinds chosen by the authors, no real sensors. Run:
``python -m aegisflow_dr.attribution_eval [--groups N] [--seed S] [--json]``.
"""
import argparse
import json
from random import Random

from . import hypotheses, relations, relations_eval as R, segments
from .baseline import build_baseline
from .check_evaluation import wilson

VERSION = "1"
RELATION = ("decouple_all", "decouple_late", "lag_8", "lag_20")
SENSOR = {"noise_pressure": ("pressure_kpa", "noise", 4.0), "noise_temp": ("temp_c", "noise", 2.0),
          "unit_pressure": ("pressure_kpa", "unit", 10.0)}
CHANGED = {"decouple_all": "pressure_kpa", "decouple_late": "pressure_kpa", "lag_8": None, "lag_20": None,
           **{name: spec[0] for name, spec in SENSOR.items()}}
VARIANTS = RELATION + tuple(SENSOR)
INDEX = {"temp_c": 1, "pressure_kpa": 2}
STARTS = (100, 299)


def files(group, variant, seed=R.SEED):
    """(reference bytes, current bytes, faulty sensor or None) of one case."""
    reference = R.csv_bytes(R.series(group, "clean", seed, file=0)[0])
    if variant in RELATION:
        return reference, R.csv_bytes(R.series(group, variant, seed)[0]), CHANGED[variant]
    sensor, kind, size = SENSOR[variant]
    rows, _ = R.series(group, "clean", seed)
    rng = Random("attribution-eval:%d:%d:%s" % (seed, group, variant))
    start, i = rng.randint(*STARTS), INDEX[sensor]
    for row in rows[start:]:
        row[i] = "%.3f" % (float(row[i]) * size if kind == "unit" else float(row[i]) + rng.gauss(0, size))
    return reference, R.csv_bytes(rows), sensor


def judge(reference, current):
    """The attribution of the temp-pressure finding of ``current``, or None when the window check names none."""
    described = relations.describe([reference], current)
    record = build_baseline([reference])
    flagged = [c for c, _ in segments.flagged(segments.describe(record, current, [reference]))]
    links = relations.attribute(described, hypotheses.investigate(record, current), flagged)
    return next((a for a in links if (a["a"], a["b"]) == R.PAIR and a["category"] == "relationship"), None)


def score(variant, changed, link):
    """(points to the changed sensor, wrong blame) of one attribution."""
    blamed = {s["sensor"] for s in link["sensors"]}
    named = blamed | set(link["flagged"])
    points = named == ({changed} if changed else set())
    wrong = bool(blamed) if variant in RELATION else bool(blamed - {changed})
    return points, wrong


def run(groups=R.GROUPS, seed=R.SEED):
    cases = []
    for group in range(groups):
        for variant in VARIANTS:
            reference, current, changed = files(group, variant, seed)
            link = judge(reference, current)
            points, wrong = score(variant, changed, link) if link else (False, False)
            cases.append({"group": group, "variant": variant, "found": link is not None, "status": link and link["status"],
                          "points": points, "wrong": wrong})
    return cases


def _rate(hits, n):
    return {"hits": hits, "n": n, "rate": round(hits / n, 4) if n else None,
            "ci95": [round(x, 4) for x in wilson(hits, n)] if n else None}


def summarise(cases, seed=R.SEED):
    by = {}
    for variant in VARIANTS:
        rows = [c for c in cases if c["variant"] == variant]
        found = [c for c in rows if c["found"]]
        statuses = {}
        for c in found:
            statuses[c["status"]] = statuses.get(c["status"], 0) + 1
        by[variant] = {"files": len(rows), "found": len(found), "points": _rate(sum(c["points"] for c in found), len(found)),
                       "wrong": _rate(sum(c["wrong"] for c in found), len(found)), "statuses": dict(sorted(statuses.items()))}
    found = [c for c in cases if c["found"]]
    return {"version": VERSION, "seed": seed, "groups": len({c["group"] for c in cases}), "by_variant": by,
            "points": _rate(sum(c["points"] for c in found), len(found)),
            "wrong": _rate(sum(c["wrong"] for c in found), len(found))}


def _show(rate):
    if rate["rate"] is None:
        return "n/a"
    return "%d/%d (%.0f%%) [%.0f–%.0f%%]" % (rate["hits"], rate["n"], 100 * rate["rate"], 100 * rate["ci95"][0],
                                            100 * rate["ci95"][1])


def markdown(summary):
    lines = ["| Variant | Changed sensor | Files | Break named | Points to the changed sensor | Wrong blame | Statuses |",
             "|---|---|---|---|---|---|---|"]
    for variant in VARIANTS:
        row = summary["by_variant"][variant]
        statuses = ", ".join("%s %d" % item for item in row["statuses"].items()) or "none"
        lines.append("| %s | %s | %d | %d | %s | %s | %s |" % (variant, CHANGED[variant] or "none (alignment)", row["files"],
                                                              row["found"], _show(row["points"]), _show(row["wrong"]),
                                                              statuses))
    lines += ["", "All scored files: points to the changed sensor %s; wrong blame %s." % (_show(summary["points"]),
                                                                                        _show(summary["wrong"]))]
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m aegisflow_dr.attribution_eval")
    parser.add_argument("--groups", type=int, default=R.GROUPS)
    parser.add_argument("--seed", type=int, default=R.SEED)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    summary = summarise(run(args.groups, args.seed), args.seed)
    return json.dumps(summary, indent=1, sort_keys=True) if args.json else markdown(summary)


if __name__ == "__main__":  # pragma: no cover
    print(main())
