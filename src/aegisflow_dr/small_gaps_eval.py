# SPDX-License-Identifier: Apache-2.0
"""Small empty stretches and uneven clocks: what the two added rules find, and what they cost on healthy files.

The rules are ``baseline.empty_rose`` (a smaller rise of the empty share counts when the references hardly ever lose the
value) and ``timestamp_irregular`` in ``profiling``. Both were written down before this was run, on groups no other
measurement uses. Files are ``methods_eval``'s coupled machine: three references of 400 records and one new file.

* ``run_N`` / ``scattered_N``: N empty values of one sensor, in a row or anywhere;
* ``late_N``: N records stamped half a step late;
* healthy: ``clean``; ``jitter`` (every stamp off by up to 15% of the step, in the references too or not);
  ``gappy`` (references and new file both lose 3% of one sensor's values); ``gappy_more`` (the new file loses 5%).

*Found* is the finding on the planted column. *Before* is the rule that was there: a rise of more than 10 points, or more
than 20% empty; nothing looked for uneven steps. Generated data only.
Run: ``python -m aegisflow_dr.small_gaps_eval [--groups N] [--jobs N] [--json]``.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import datetime as dt
import json
from random import Random

from . import methods_eval as me, twin_eval
from .baseline import EMPTY_RATE_DELTA, build_baseline, compare
from .check_evaluation import wilson
from .profiling import EMPTY_RATE, parse_timestamp, profile_csv

FIRST, GROUPS = 2430, 100
SIZES, LATE = (10, 20, 40, 80), (3, 5, 10)
EMPTIES = tuple("%s_%d" % (kind, n) for kind in ("run", "scattered") for n in SIZES)
CLOCKS = tuple("late_%d" % n for n in LATE)
HEALTHY = ("clean", "jitter_new", "jitter_both", "gappy", "gappy_more")
VARIANTS = EMPTIES + CLOCKS + HEALTHY
STEP = 60


def _blank(columns, sensor, rng, count, in_a_row=False):
    start = rng.randint(0, me.RECORDS - count)
    for i in range(start, start + count) if in_a_row else rng.sample(range(me.RECORDS), count):
        columns[sensor][i] = None


def _restamp(payload, seconds):
    """The file with ``seconds[i]`` added to the time stamp of record i."""
    head, *rows = payload.decode().splitlines()
    out = [head]
    for row, extra in zip(rows, seconds):
        stamp, rest = row.split(",", 1)
        out.append("%s,%s" % ((parse_timestamp(stamp) + dt.timedelta(seconds=extra)).isoformat(), rest))
    return ("\n".join(out) + "\n").encode()


def files(group, variant):
    """(reference payloads, new payload, the sensor that loses values)."""
    rng = Random("small-gaps:%d:%s" % (group, variant))
    sensor = rng.choice(sorted(twin_eval.DRIVEN))
    refs, new = me.references("coupled", group), me._healthy("coupled", group, me.REFERENCES)
    kind, _, size = variant.partition("_")
    if variant in EMPTIES:
        _blank(new, sensor, rng, int(size), in_a_row=kind == "run")
    elif kind == "gappy":
        for columns in refs:
            _blank(columns, sensor, rng, 12)
        _blank(new, sensor, rng, 20 if size else 12)
    payloads = [me.csv_bytes(columns, i) for i, columns in enumerate(refs + [new])]
    if variant in CLOCKS:
        late = set(rng.sample(range(1, me.RECORDS - 1), int(size)))
        payloads[-1] = _restamp(payloads[-1], [STEP / 2 if i in late else 0 for i in range(me.RECORDS)])
    elif kind == "jitter":
        for i in range(len(payloads)) if size == "both" else [len(payloads) - 1]:
            payloads[i] = _restamp(payloads[i], [rng.uniform(-0.15, 0.15) * STEP for _ in range(me.RECORDS)])
    return payloads[:-1], payloads[-1], sensor


def one(group):
    out = []
    for variant in VARIANTS:
        refs, new, sensor = files(group, variant)
        base = build_baseline(refs)
        profile = profile_csv(new)
        rose = {f["column"] for f in compare(base, new)["findings"] if f["check"] == "empty_rate_change"}
        many = {f["column"] for f in profile["findings"] if f["check"] == "empty_rate"}
        uneven = any(f["check"] == "timestamp_irregular" for f in profile["findings"])
        shares = {c["name"]: c["empty"] / profile["records"] for c in profile["columns"]}
        before = {name for name, share in shares.items()
                  if share - base["empty_share"][name] > EMPTY_RATE_DELTA or share > EMPTY_RATE}
        now = rose | many
        if variant in CLOCKS:
            out.append((variant, False, uneven, bool(now)))
        elif variant in EMPTIES:
            out.append((variant, sensor in before, sensor in now, bool(now - {sensor}) or uneven))
        else:
            out.append((variant, bool(before), bool(now) or uneven, False))
    return out


def evaluate(groups=GROUPS, jobs=1, pool=ProcessPoolExecutor):
    numbers = range(FIRST, FIRST + groups)
    if jobs > 1:
        with pool(jobs) as workers:
            results = list(workers.map(one, numbers))
    else:
        results = [one(g) for g in numbers]
    report = {}
    for variant in VARIANTS:
        rows = [r for result in results for r in result if r[0] == variant]
        report[variant] = {"files": len(rows), "before": sum(r[1] for r in rows), "now": sum(r[2] for r in rows),
                           "elsewhere": sum(r[3] for r in rows)}
    return {"first": FIRST, "groups": groups, "variants": report}


def render(report):
    lines = ["| New file | Flagged before | Flagged now | Another column flagged |", "|---|---|---|---|"]
    for variant, r in report["variants"].items():
        low, high = wilson(r["now"], r["files"])
        lines.append("| %s | %d/%d | %d/%d (%.0f–%.0f%%) | %d |" % (variant, r["before"], r["files"], r["now"], r["files"],
                                                                  100 * low, 100 * high, r["elsewhere"]))
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--groups", type=int, default=GROUPS)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    report = evaluate(args.groups, args.jobs)
    print(json.dumps(report, indent=1) if args.json else render(report))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
