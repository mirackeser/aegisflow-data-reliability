# SPDX-License-Identifier: Apache-2.0
"""Measurement of the trend projection (``forecast.project``) on generated files whose future is known.

Each group is a process written like ``baseline_eval``'s generator (the same daily cycle, noise and sampling, seeded
by the group number), cut into files of 400 records. Files 0-2 are the reference, the next ``FILES`` are analysed one
after another. In every setting the whole ``temp_c`` level of each file also varies by a random ``JITTER_SD``, as
plants differ from file to file; the settings add, from the first new file on (s is the sd of the reference):

- ``steady``: nothing more (the control);
- ``slow`` and ``fast``: a drift of 0.2 s and 0.35 s per file;
- ``onset``: nothing for four files, then 0.35 s per file;
- ``step``: 1.5 s at once, at the fifth new file;
- ``walk``: a random walk with steps of 0.2 s, which looks like a trend for a while and has none.

The distance of each file is measured from its CSV bytes as the page does. After each of the files ``MIN_POINTS`` to
``FILES - HORIZON`` the projection is made from the files so far, with the default limit, and compared with the files
that follow:

- *projected*: how often a trend is projected at all. In ``steady`` and ``step`` every one is false;
- *inside*: the next distance falls in the interval (``forecast.LEVEL`` of them should);
- *error*: the mean absolute error of the projected next distance, and of saying "the same as the last one" at the
  same moments;
- *reaching the limit*: of the projections that say so, how often a file reaches it within the horizon and within the
  stated range (``earliest`` to ``latest``); and of the moments followed by a crossing, how often it was announced.
  Moments already at the limit are left out.

The settings, sizes, the limit and the group range were fixed before the measurement, with ``forecast``'s constants.
Scope: generated series, one changing sensor, straight drifts, which suit a straight line; moments of one group share
files, so they are not independent and the intervals below are too narrow. Rates carry their counts and a Wilson 95%
interval. Run: ``python -m aegisflow_dr.forecast_eval [--groups N] [--json]``.
"""
import argparse
import datetime as dt
import json
import math
from random import Random
from statistics import fmean, pstdev

from . import baseline_eval as be, forecast
from .check_evaluation import wilson
from .profiling import read_table

VERSION = "1"
# Fresh group numbers: earlier measurements use 0-199, 300-359, 400-459, 600-639, 700-739, 900-979, 1000-1039 and
# 3000-3029.
FIRST, GROUPS, START, FILES = 1100, 40, 3, 14
JITTER_SD, STEP_SD, WALK_SD, ONSET, STEP_AT = 0.15, 1.5, 0.2, 4, 5
RATE = {"slow": 0.2, "fast": 0.35, "onset": 0.35}
SETTINGS = ("steady", "slow", "fast", "onset", "step", "walk")


def _files(group):
    """The group's files as row lists, before any change."""
    rng = Random("forecast-eval:%d" % group)
    amplitude, sigma, phase = rng.choice((1.0, 3.0)), rng.choice((0.2, 0.5)), rng.random() * 6.28
    out = []
    for k in range(START + FILES):
        rows = []
        for i in range(k * be.BATCH, (k + 1) * be.BATCH):
            temp = 20 + amplitude * math.sin(2 * math.pi * i / be.PERIOD + phase) + rng.gauss(0, sigma)
            rows.append([be.START + dt.timedelta(seconds=be.STEP_SECONDS * i), "%.3f" % temp,
                         "%.3f" % (100 + rng.gauss(0, 1)), "%.3f" % (5 + rng.gauss(0, 1))])
        out.append(rows)
    return out


def levels(group, setting):
    """How far temp_c is moved in each new file, in s: the setting's change plus the file-to-file variation."""
    rng = Random("forecast-eval:%d:%s" % (group, setting))
    out, walk = [], 0.0
    for k in range(1, FILES + 1):
        walk += rng.gauss(0, WALK_SD)
        change = {"steady": 0.0, "step": STEP_SD if k >= STEP_AT else 0.0, "walk": walk,
                  "onset": RATE["onset"] * max(0, k - ONSET)}.get(setting, RATE.get(setting, 0) * k)
        out.append(change + rng.gauss(0, JITTER_SD))
    return out


def _temps(payload):
    return [float(row[1]) for row in read_table(payload)[1]]


def distances(group, setting):
    """The distance of each new file's temp_c mean from the reference, in reference sd, read back from its bytes."""
    files = _files(group)
    reference = [v for rows in files[:START] for v in _temps(be._csv(rows))]
    mean, sd = fmean(reference), pstdev(reference)
    out = []
    for rows, move in zip(files[START:], levels(group, setting)):
        moved = [[r[0], "%.3f" % (float(r[1]) + move * sd), r[2], r[3]] for r in rows]
        out.append(round((fmean(_temps(be._csv(moved))) - mean) / sd, 3))
    return out


def moments(values):
    """One record per projection made along a series of distances."""
    out = []
    for k in range(forecast.MIN_POINTS, FILES - forecast.HORIZON + 1):
        made, future = forecast.project(values[:k]), values[k:k + forecast.HORIZON]
        crossed = next((i for i, v in enumerate(future, 1) if abs(v) >= made["limit"]), None)
        item = {"file": k, "state": made["state"], "projected": made["next"] is not None, "crossed": crossed,
                "open": abs(values[k - 1]) < made["limit"], "said": made["state"] == "reaches", "in_range": None,
                "inside": None, "error": None, "error_last": None, "off": None}
        if item["projected"]:
            low, point, high = made["next"]
            item.update(inside=low <= values[k] <= high, error=abs(values[k] - point),
                        error_last=abs(values[k] - values[k - 1]))
        if item["said"]:
            latest = made["latest"] or forecast.HORIZON
            item["in_range"] = crossed is not None and made["earliest"] <= crossed <= latest
            item["off"] = None if crossed is None else abs(crossed - made["steps"])
        out.append(item)
    return out


def run(groups=GROUPS, first=FIRST):
    return [{"group": group, "setting": setting, **item} for group in range(first, first + groups)
            for setting in SETTINGS for item in moments(distances(group, setting))]


def _rate(hits, n):
    low, high = wilson(hits, n) if n else (None, None)
    return {"hits": hits, "n": n, "low": low, "high": high}


def _mean(values):
    return round(fmean(values), 3) if values else None


def summarise(rows):
    out = {}
    for setting in SETTINGS:
        mine = [r for r in rows if r["setting"] == setting]
        made, said = [r for r in mine if r["projected"]], [r for r in mine if r["said"]]
        due = [r for r in mine if r["open"] and r["crossed"] is not None]
        out[setting] = {
            "projected": _rate(len(made), len(mine)),
            "groups": len({r["group"] for r in made}),
            "inside": _rate(sum(r["inside"] for r in made), len(made)),
            "error": _mean([r["error"] for r in made]), "error_last": _mean([r["error_last"] for r in made]),
            "said_crossed": _rate(sum(r["crossed"] is not None for r in said), len(said)),
            "said_in_range": _rate(sum(r["in_range"] for r in said), len(said)),
            "off": _mean([r["off"] for r in said if r["off"] is not None]),
            "announced": _rate(sum(r["said"] for r in due), len(due))}
    return out


def _show(rate):
    if not rate["n"]:
        return "n/a"
    return "%d/%d (%.1f%%, [%.1f, %.1f])" % (rate["hits"], rate["n"], 100 * rate["hits"] / rate["n"],
                                             100 * rate["low"], 100 * rate["high"])


def _number(value):
    return "n/a" if value is None else "%.3f" % value


def markdown(summary, groups=GROUPS, first=FIRST):
    lines = ["Groups %d-%d, version %s, limit %g sd." % (first, first + groups - 1, VERSION, forecast.DEFAULT_LIMIT), "",
             "| Setting | Trend projected | Groups with one | Next file inside | Error (sd) | Error of \"same as last\" (sd) |",
             "|---|---|---|---|---|---|"]
    for name, item in summary.items():
        lines.append("| %s | %s | %d | %s | %s | %s |" % (name, _show(item["projected"]), item["groups"],
                     _show(item["inside"]), _number(item["error"]), _number(item["error_last"])))
    lines += ["", "| Setting | Said \"reaches the limit\", and it did | Within the stated range | Mean error (analyses) | "
              "Crossings announced |", "|---|---|---|---|---|"]
    for name, item in summary.items():
        lines.append("| %s | %s | %s | %s | %s |" % (name, _show(item["said_crossed"]), _show(item["said_in_range"]),
                     _number(item["off"]), _show(item["announced"])))
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--groups", type=int, default=GROUPS)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    summary = summarise(run(args.groups))
    print(json.dumps(summary, indent=2) if args.json else markdown(summary, args.groups))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
