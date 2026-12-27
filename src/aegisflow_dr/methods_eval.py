# SPDX-License-Identifier: Apache-2.0
"""All detection methods on the same files, under one rule: common methods, AegisFlow layer by layer, and all of it.

Every method gets the same three healthy reference files and the same new file, and never the injected fault. Two
generated worlds: ``separate`` (``baseline_eval``'s process, three sensors that do not depend on each other) and
``coupled`` (``twin_eval``'s machine, one load drives three sensors).

Healthy files: ``clean``; ``process`` (coupled only: the load rises by one standard deviation, every sensor is right).
Faults, each from a seeded record in [100, 250] on, on a seeded sensor (sizes in standard deviations of the reference):
``offset`` +1; ``unit`` x 10; ``noise`` to 3 times the spread; ``stuck`` one held value; ``gap`` 80 empty values in a
row; ``scattered`` 80 empty values anywhere; ``spike`` 6 values 8 off; ``drift`` to +2 at the end; ``intermittent``
+2 in every other stretch of 20 records; ``offset_spike`` both; ``replacement`` a new sensor that reads 1.5 times the
swing around a level 0.5 lower; ``two_offsets`` the same +1 on two sensors; ``clock`` (coupled only) 5 records late.

Methods. The first four judge single records:

- ``range``: outside the smallest and largest reference value; ``three_sigma``: outside mean +- 3 sd;
- ``isolation_forest``: 100 trees of 256 records over all sensors together (Liu et al. 2008);
- ``lof``: local outlier factor with 20 neighbours over all sensors together (Breunig et al. 2000), 400 reference records.

An outlying record is normal now and then, so all four get the same rule for a file: it is flagged when it has more than
twice as many outlying records as any reference file judged by the other two, and more than 3. For the last two a record
is outlying above the 99th percentile of those held-out scores. Empty values are replaced by the reference mean for them,
which they need. They judge whole records and name no sensor.

AegisFlow, each layer added to the one before: ``fixed`` (reference comparison and in-file checks), ``segments`` (change
point and drift), ``relations`` (window relations), ``twin`` (the sensor the twin singles out), ``full``: the same, but a
sensor whose only findings are level changes and whose twin agrees is read as part of a process change, not as a fault.

Every fault is planted in the group's clean file. It is *found* when the method names a faulty sensor that it does not
name in that clean file; for the two methods without sensors, when it flags the file and not the clean one. A sensor that
is flagged anyway is no detection. A healthy file is right when nothing is flagged. Precision is found faults against
found faults plus flagged healthy files. ``named`` asks for exactly the faulty sensors.
The start is the record named first (``full``) or the record at which the count passes the limit (the first four). The
rules and sizes were fixed before the first run. ``best`` also tries other limits for the four record methods and keeps
the one that would have served each best on these files. A broken relation names two sensors, not one, so ``relations``
flags a file but counts as no found fault. Scope: generated data, faults and checks by the same authors.
Run: ``python -m aegisflow_dr.methods_eval [--groups N] [--jobs N] [--json]``.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import datetime as dt
import json
import math
from random import Random
from statistics import fmean, median, pstdev
import time
import tracemalloc

from . import baseline_eval as be, hypotheses, relations, segments, sensor_team, twin, twin_eval
from .baseline import build_baseline, compare
from .check_evaluation import wilson
from .profiling import profile_csv

VERSION = "1"
# Fresh group numbers, see twin_eval for the ones in use.
FIRST, GROUPS, RECORDS, REFERENCES = 1500, 30, 400, 3
FAULTS = ("offset", "unit", "noise", "stuck", "gap", "scattered", "spike", "drift", "intermittent", "offset_spike",
          "replacement", "two_offsets", "clock")
WORLDS = {"separate": ("clean",) + FAULTS[:-1], "coupled": ("clean", "process") + FAULTS}
MECHANISM = {"offset": "calibration_offset", "unit": "unit_change", "noise": "noise_increase", "stuck": "stuck_sensor",
             "gap": "field_outage", "scattered": "intermittent_loss"}
NO_START = ("scattered", "spike")
RECORD_METHODS = ("range", "three_sigma", "isolation_forest", "lof")
LAYERS = ("fixed", "segments", "relations", "twin", "full")
METHODS = RECORD_METHODS + LAYERS
NAMING = ("range", "three_sigma") + LAYERS
TREES, SAMPLE, NEIGHBOURS, LOF_POINTS, QUANTILE = 100, 256, 20, 400, 0.99
MARGIN, LEAST = 2, 3
MARGINS = (0.25, 0.5, 0.75, 1, 1.25, 1.5, 2, 2.5, 3, 4)  # tried afterwards, to give the record methods their best limit
LEVEL_CHECKS = {"distribution_shift", "level_shift", "change", "drift"}
START = dt.datetime(2026, 1, 1)


# ---------- the files ----------

def _healthy(world, group, file, process=False):
    """{sensor: values} of one healthy file."""
    if world == "coupled":
        kind = "reference" if file < REFERENCES else "process" if process else "clean"
        return twin_eval.values(group, kind, file)[0]
    record = be._process(group)
    rows = [record(file * RECORDS + i) for i in range(RECORDS)]
    return {name: [float(row[i + 1]) for row in rows] for i, name in enumerate(be.NUMERIC)}


def _inject(columns, fault, sensor, sd, mean, start, rng):
    """Plant ``fault`` in place; ``start`` is a zero-based index."""
    x = columns[sensor]
    after = range(start, len(x))
    if fault in ("offset", "offset_spike", "two_offsets"):
        for i in after:
            x[i] += sd
    if fault in ("spike", "offset_spike"):
        for i in rng.sample(range(len(x)), 6):
            x[i] += rng.choice((-8, 8)) * sd
    elif fault == "unit":
        for i in after:
            x[i] *= 10
    elif fault == "noise":
        for i in after:
            x[i] += rng.gauss(0, math.sqrt(8) * sd)
    elif fault == "stuck":
        x[start:] = [x[start]] * len(after)
    elif fault == "gap":
        x[start:start + 80] = [None] * 80
    elif fault == "scattered":
        for i in rng.sample(range(len(x)), 80):
            x[i] = None
    elif fault == "drift":
        for i in after:
            x[i] += 2 * sd * (i - start + 1) / len(after)
    elif fault == "intermittent":
        for i in after:
            x[i] += 2 * sd if (i - start) // 20 % 2 == 0 else 0
    elif fault == "replacement":
        for i in after:
            x[i] = mean - 0.5 * sd + 1.5 * (x[i] - mean)
    elif fault == "clock":
        x[start:] = x[start - 5:-5]


def csv_bytes(columns, file):
    names = list(columns)
    rows = [",".join([(START + dt.timedelta(minutes=file * RECORDS + i)).isoformat()]
                     + ["" if columns[n][i] is None else "%.4f" % columns[n][i] for n in names]) for i in range(RECORDS)]
    return ("\n".join(["ts," + ",".join(names)] + rows) + "\n").encode()


def references(world, group):
    return [_healthy(world, group, r) for r in range(REFERENCES)]


def current(world, group, variant, refs):
    """(columns of the new file, the faulty sensors, the first faulty record or None)."""
    rng = Random("methods-eval:%s:%d:%s" % (world, group, variant))
    columns = _healthy(world, group, REFERENCES, process=variant == "process")
    if variant not in FAULTS:
        return columns, [], None
    pool = sorted(twin_eval.DRIVEN if world == "coupled" else be.NUMERIC)
    sensors, start = sorted(rng.sample(pool, 2 if variant == "two_offsets" else 1)), rng.randint(100, 250)
    for sensor in sensors:
        seen = [v for r in refs for v in r[sensor]]
        _inject(columns, variant, sensor, pstdev(seen), fmean(seen), start, rng)
    return columns, sensors, None if variant in NO_START else start + 1


# ---------- the methods that judge single records ----------

class _Forest:
    """Isolation forest: outliers are separated from the others by few random cuts."""

    def __init__(self, points, seed):
        rng = Random(seed)
        self.size = min(SAMPLE, len(points))
        height = math.ceil(math.log2(self.size))
        self.trees = [self._grow(rng.sample(points, self.size), height, rng) for _ in range(TREES)]

    @staticmethod
    def _path(n):
        """The mean depth of an unsuccessful search among n points."""
        return 0.0 if n < 2 else 2 * (math.log(n - 1) + 0.5772156649) - 2 * (n - 1) / n if n > 2 else 1.0

    def _grow(self, points, height, rng):
        axis = rng.randrange(len(points[0])) if points else 0
        low, high = min((p[axis] for p in points), default=0), max((p[axis] for p in points), default=0)
        if height == 0 or len(points) < 2 or low == high:
            return self._path(len(points))
        cut = rng.uniform(low, high)
        return (axis, cut, self._grow([p for p in points if p[axis] < cut], height - 1, rng),
                self._grow([p for p in points if p[axis] >= cut], height - 1, rng))

    def score(self, point):
        total = 0.0
        for node in self.trees:
            while isinstance(node, tuple):
                total += 1
                node = node[2] if point[node[0]] < node[1] else node[3]
            total += node
        return 2 ** (-total / TREES / self._path(self.size))


class _Lof:
    """Local outlier factor of a new point: how much thinner its neighbourhood is than that of its neighbours."""

    def __init__(self, points, seed=None):
        self.points = points[::-(-len(points) // LOF_POINTS)]
        near = [self._near(p, skip=i) for i, p in enumerate(self.points)]
        self.reach = [n[-1][0] for n in near]
        self.density = [self._density(n) for n in near]

    def _near(self, point, skip=None):
        return sorted((math.dist(point, p), i) for i, p in enumerate(self.points) if i != skip)[:NEIGHBOURS]

    def _density(self, near):
        return len(near) / max(1e-9, sum(max(d, self.reach[i]) for d, i in near))

    def score(self, point):
        near = self._near(point)
        return fmean(self.density[i] for _, i in near) / self._density(near)


def _scaler(files):
    out = {}
    for name in files[0]:
        seen = [v for f in files for v in f[name]]
        out[name] = (fmean(seen), pstdev(seen) or 1.0)
    return out


def _points(columns, scale):
    """One standardised point per record; an empty value becomes the reference mean."""
    return [tuple(0.0 if columns[n][i] is None else (columns[n][i] - m) / sd for n, (m, sd) in scale.items())
            for i in range(len(columns[next(iter(scale))]))]


def _band(files, method):
    out = {}
    for name in files[0]:
        seen = [v for f in files for v in f[name]]
        if method == "range":
            out[name] = (min(seen), max(seen))
        else:
            m, sd = fmean(seen), pstdev(seen)
            out[name] = (m - 3 * sd, m + 3 * sd)
    return out


def _outside(columns, band):
    return {n: [v is not None and not low <= v <= high for v in columns[n]] for n, (low, high) in band.items()}


class Records:
    """A record method, with its limits taken from each reference file judged by the other two."""

    def __init__(self, method, refs):
        self.method, held = method, []
        folds = [(r, [o for o in refs if o is not r]) for r in refs]
        if method in ("range", "three_sigma"):
            self.band = _band(refs, method)
            held = [_outside(r, _band(rest, method)) for r, rest in folds]
        else:
            self.make = _Forest if method == "isolation_forest" else _Lof
            self.scale = _scaler(refs)
            self.model = self.make([p for r in refs for p in _points(r, self.scale)], 0)
            scores = []
            for r, rest in folds:
                model = self.make([p for o in rest for p in _points(o, self.scale)], 0)
                scores.append([model.score(p) for p in _points(r, self.scale)])
            pooled = sorted(s for part in scores for s in part)
            self.cut = pooled[int(QUANTILE * len(pooled))]
            held = [{"": [s > self.cut for s in part]} for part in scores]
        self.usual = {n: max(sum(h[n]) for h in held) for n in held[0]}

    def judge(self, columns):
        """{sensor ("" for the whole record): the record at which the count passes the limit}."""
        return self.at(self.hits(columns), MARGIN)

    def at(self, hits, margin):
        limits = {n: int(max(LEAST, margin * self.usual[n])) for n in hits}
        return {n: h[limits[n]] + 1 for n, h in hits.items() if len(h) > limits[n]}

    def hits(self, columns):
        """{sensor or "": the outlying records}."""
        if self.method in ("range", "three_sigma"):
            marks = _outside(columns, self.band)
        else:
            marks = {"": [self.model.score(p) > self.cut for p in _points(columns, self.scale)]}
        return {name: [i for i, f in enumerate(flags) if f] for name, flags in marks.items()}


# ---------- AegisFlow ----------

def layers(refs, base, usual, payload):
    """({layer: {sensor: first record or None}}, evidence for the root cause, seconds per step)."""
    clock, seconds, found = time.perf_counter, {}, {}

    def note(sensor, check, record=None):
        found.setdefault(sensor or "", []).append((check, record))

    def named():
        # the change point says best where a fault starts; then the in-file checks, the twin and the relation
        order = ("change", "in_file", "twin")
        out = {}
        for sensor, notes in found.items():
            places = sorted((order.index(c) if c in order else 1, r) for c, r in notes if r is not None)
            out[sensor] = places[0][1] if places else None
        return out
    out, begin = {}, clock()
    comparison, profile = compare(base, payload), profile_csv(payload)
    for f in comparison["findings"]:
        note(f["column"], f["check"])
    for f in profile["findings"]:
        if (f["check"], f["column"]) not in usual:
            note(f["column"], f["check"], f["records"][0] if f["records"] else None)
    out["fixed"], seconds["fixed"], begin = named(), clock() - begin, clock()
    described = segments.describe(base, payload, refs)
    changes = {c["column"]: c["change"] for c in described["columns"]}
    for sensor, kind in segments.flagged(described):
        note(sensor, kind, changes[sensor]["record"] if kind == "change" else None)
    out["segments"], seconds["segments"], begin = named(), clock() - begin, clock()
    investigation = hypotheses.investigate(base, payload)
    broken = relations.describe(refs, payload)
    out["relations"] = dict(out["segments"])
    for finding, why in zip(broken["findings"], relations.attribute(broken, investigation, list(out["segments"]))):
        if why["status"] == "between":  # a relation broke and no sensor of it has a finding: the file is flagged, no sensor named
            out["relations"].setdefault("", finding["intervals"][0]["first_record"])
    seconds["relations"], begin = clock() - begin, clock()
    twins = twin.describe(refs, payload)
    out["twin"] = dict(out["relations"])
    odd = twins["isolated"]
    if odd:
        first = next(s for s in twins["sensors"] if s["sensor"] == odd)["departures"][0]["first_record"]
        out["twin"][odd] = out["twin"].get(odd) or first
        out["twin"].pop("", None)  # the broken relation now has a sensor
    agree = {s["sensor"] for s in twins["sensors"] if s["status"] == "agrees"}
    out["full"] = {s: r for s, r in out["twin"].items()
                   if not (s in agree and {c for c, _ in found.get(s, ())} <= LEVEL_CHECKS)}
    seconds["twin"], seconds["full"] = clock() - begin, 0.0
    return out, {"investigation": investigation, "profile": profile, "segments": described}, seconds


def _cause(evidence, base, variant, sensors, sd):
    """The mechanism ranking and the proposed correction for a fault that has a mechanism in the catalog."""
    record, truth = evidence["investigation"], (MECHANISM[variant], sensors[0])
    by_id = {h["id"]: h for h in record["hypotheses"]}
    ranked = [(h["mechanism"], h["column"]) if h["status"] == "supported" else None for h in (by_id[i] for i in record["ranking"][:3])]
    fixes = sensor_team.corrections(record, base, evidence["profile"], evidence["segments"])["corrections"]
    out = {"top1": ranked[:1] == [truth], "top3": truth in ranked,
           "abstained": record["verdict"] in ("none_supported", "no_observations"), "proposal": None}
    if variant in ("offset", "unit"):
        value = {"offset": sd, "unit": 10.0}[variant]
        mine = [f for f in fixes if f["column"] == sensors[0] and f["mechanism"] == MECHANISM[variant]]
        out["proposal"] = "none" if not mine else "right" if abs(mine[0]["value"] - value) <= 0.25 * value else "off"
    return out


# ---------- the run ----------

def _found(method, said, clean, sensors):
    """Whether a faulty sensor is named that the clean file does not have (the file itself, for methods without sensors)."""
    return bool((set(said) - set(clean)) & ({""} if method not in NAMING else set(sensors)))


def one(group):
    """Every file of one group: what each method said about it."""
    cases = []
    for world, variants in WORLDS.items():
        refs = references(world, group)
        payloads = [csv_bytes(r, i) for i, r in enumerate(refs)]
        base = build_baseline(payloads)
        usual = {(f["check"], f["column"]) for r in payloads for f in profile_csv(r)["findings"]}
        simple = {m: Records(m, refs) for m in RECORD_METHODS}
        for variant in variants:
            columns, sensors, start = current(world, group, variant, refs)
            said, evidence, _ = layers(payloads, base, usual, csv_bytes(columns, REFERENCES))
            hits = {m: r.hits(columns) for m, r in simple.items()}
            said.update({m: r.at(hits[m], MARGIN) for m, r in simple.items()})
            loose = {m: [set(r.at(hits[m], k)) for k in MARGINS] for m, r in simple.items()}
            if variant == "clean":
                clean, clean_loose = said, loose
            found = {m: _found(m, said[m], clean[m], sensors) for m in METHODS}
            tried = {m: [_found(m, a, b, sensors) if sensors else bool(a) for a, b in zip(loose[m], clean_loose[m])] for m in loose}
            case = {"world": world, "group": group, "variant": variant, "sensors": sensors, "start": start, "said": said,
                    "found": found, "tried": tried, "cause": None}
            if variant in MECHANISM:
                case["cause"] = _cause(evidence, base, variant, sensors, pstdev(v for r in refs for v in r[sensors[0]]))
            cases.append(case)
    return cases


def run(groups=GROUPS, first=FIRST, jobs=1):
    todo = range(first, first + groups)
    if jobs > 1:
        with ProcessPoolExecutor(jobs) as pool:
            return [case for part in pool.map(one, todo) for case in part]
    return [case for group in todo for case in one(group)]


def cost(group=FIRST, variants=("clean", "offset", "stuck")):
    """{method: median milliseconds per new file, peak megabytes}; what is learned once from the references is left out
    for the record methods, and AegisFlow has no such step: it reads the references with every file."""
    refs = references("coupled", group)
    payloads = [csv_bytes(r, i) for i, r in enumerate(refs)]
    base = build_baseline(payloads)
    files = [current("coupled", group, v, refs)[0] for v in variants]
    out = {}
    for m in RECORD_METHODS:
        judge, spent = Records(m, refs).judge, []
        for columns in files:
            begin = time.perf_counter()
            judge(columns)
            spent.append(time.perf_counter() - begin)
        tracemalloc.start()
        judge(files[0])
        out[m] = {"ms": 1000 * median(spent), "mb": tracemalloc.get_traced_memory()[1] / 1e6}
        tracemalloc.stop()
    parts = [layers(payloads, base, set(), csv_bytes(c, REFERENCES))[2] for c in files]
    tracemalloc.start()
    layers(payloads, base, set(), csv_bytes(files[0], REFERENCES))
    peak = tracemalloc.get_traced_memory()[1] / 1e6
    tracemalloc.stop()
    for i, layer in enumerate(LAYERS):
        out[layer] = {"ms": 1000 * median(sum(p[x] for x in LAYERS[:i + 1]) for p in parts), "mb": peak if layer == "full" else None}
    return out


def mcnemar(only_a, only_b):
    """Exact two-sided p value of the discordant pairs."""
    n = only_a + only_b
    return min(1.0, 2 * sum(math.comb(n, k) for k in range(min(only_a, only_b) + 1)) / 2 ** n) if n else 1.0


def _rate(hits, n):
    low, high = wilson(hits, n) or (None, None)
    return {"hits": hits, "n": n, "low": low, "high": high}


def _right(case, method):
    return case["found"][method] if case["sensors"] else not case["said"][method]


def _table(cases, method):
    faults, clean = [c for c in cases if c["sensors"]], [c for c in cases if c["variant"] == "clean"]
    process = [c for c in cases if c["variant"] == "process"]
    hits, alarms = sum(c["found"][method] for c in faults), sum(bool(c["said"][method]) for c in clean + process)
    out = {"recall": _rate(hits, len(faults)), "false_clean": _rate(sum(bool(c["said"][method]) for c in clean), len(clean)),
           "false_process": _rate(sum(bool(c["said"][method]) for c in process), len(process)),
           "precision": _rate(hits, hits + alarms), "f1": _f1(hits, len(faults), alarms),
           "right": _rate(sum(_right(c, method) for c in cases), len(cases)), "named": None, "start": None}
    if method in NAMING:
        out["named"] = _rate(sum(set(c["said"][method]) == set(c["sensors"]) for c in faults), len(faults))
    if method in RECORD_METHODS or method == "full":
        errors = [abs(record - c["start"]) for c in faults if c["start"] for name, record in c["said"][method].items()
                  if record and name in ("", *c["sensors"])]
        out["start"] = {"median": median(errors), "n": len(errors)} if errors else None
    return out


def _f1(hits, faults, alarms):
    return 2 * hits / (faults + hits + alarms)


def _best(cases, method):
    """The limit that would have given the method its best F1 on these very files."""
    faults, out = sum(bool(c["sensors"]) for c in cases), []
    for i, margin in enumerate(MARGINS):
        hits = sum(c["tried"][method][i] for c in cases if c["sensors"])
        alarms = sum(c["tried"][method][i] for c in cases if not c["sensors"])
        out.append({"f1": _f1(hits, faults, alarms), "margin": margin, "recall": _rate(hits, faults), "false": _rate(alarms, len(cases) - faults)})
    return max(out, key=lambda r: r["f1"])


def summarise(cases):
    out = {"methods": {}, "worlds": {}, "variants": {}, "against": {}, "best": {m: _best(cases, m) for m in RECORD_METHODS}}
    for m in METHODS:
        out["methods"][m] = _table(cases, m)
        out["worlds"][m] = {w: _table([c for c in cases if c["world"] == w], m) for w in WORLDS}
        out["variants"][m] = {v: _rate(sum(c["found"][m] if c["sensors"] else bool(c["said"][m]) for c in rows), len(rows))
                              for v in ("clean", "process") + FAULTS for rows in [[c for c in cases if c["variant"] == v]]}
        a = sum(_right(c, "full") and not _right(c, m) for c in cases)
        b = sum(_right(c, m) and not _right(c, "full") for c in cases)
        out["against"][m] = {"only_full": a, "only_other": b, "p": mcnemar(a, b)}
    causes = [c["cause"] for c in cases if c["cause"]]
    out["cause"] = {k: _rate(sum(c[k] for c in causes), len(causes)) for k in ("top1", "top3", "abstained")}
    proposals = [c["proposal"] for c in causes if c["proposal"]]
    out["corrections"] = {k: _rate(proposals.count(k), len(proposals)) for k in ("right", "off", "none")}
    return out


def _show(rate):
    return "–" if not rate or not rate["n"] else "%d/%d (%.0f–%.0f%%)" % (rate["hits"], rate["n"], 100 * rate["low"], 100 * rate["high"])


def markdown(summary, spent, groups=GROUPS, first=FIRST):
    lines = ["Groups %d-%d, version %s." % (first, first + groups - 1, VERSION), "",
             "| Method | Faults found (recall) | Clean files flagged | Process changes flagged | Precision | F1 | Exactly the faulty sensor | Start named, median error in records |",
             "|---|---|---|---|---|---|---|---|"]
    for m, r in summary["methods"].items():
        lines.append("| %s | %s | %s | %s | %s | %.2f | %s | %s |" % (
            m, _show(r["recall"]), _show(r["false_clean"]), _show(r["false_process"]), _show(r["precision"]), r["f1"], _show(r["named"]),
            "%g (n=%d)" % (r["start"]["median"], r["start"]["n"]) if r["start"] else "–"))
    lines += ["", "| Method | Separate: found | Separate: clean flagged | Coupled: found | Coupled: clean flagged |", "|---|---|---|---|---|"]
    for m, r in summary["worlds"].items():
        lines.append("| %s | %s |" % (m, " | ".join(_show(r[w][k]) for w in WORLDS for k in ("recall", "false_clean"))))
    names = ("clean", "process") + FAULTS
    lines += ["", "| Found (faults), flagged (clean, process) | %s |" % " | ".join(METHODS), "|---" * (len(METHODS) + 1) + "|"]
    for v in names:
        lines.append("| %s | %s |" % (v, " | ".join("%d/%d" % (r["hits"], r["n"]) for m in METHODS for r in [summary["variants"][m][v]])))
    lines += ["", "| Full against | Only full right | Only the other right | p (McNemar) |", "|---|---|---|---|"]
    for m, r in summary["against"].items():
        if m != "full":
            lines.append("| %s | %d | %d | %s |" % (m, r["only_full"], r["only_other"], "< 0.001" if r["p"] < 0.001 else "%.3f" % r["p"]))
    lines += ["", "| With the limit chosen afterwards in its favour | Times the usual count | Found | Healthy files flagged | F1 |", "|---|---|---|---|---|"]
    for m, r in summary["best"].items():
        lines.append("| %s | %g | %s | %s | %.2f |" % (m, r["margin"], _show(r["recall"]), _show(r["false"]), r["f1"]))
    c, f = summary["cause"], summary["corrections"]
    lines += ["", "Root cause: first %s, among the first three %s, abstained %s." % tuple(_show(c[k]) for k in ("top1", "top3", "abstained")),
              "Correction of offset and unit: right %s, off %s, none proposed %s." % tuple(_show(f[k]) for k in ("right", "off", "none")),
              "", "| Method | Time per file (ms) | Peak memory (MB) |", "|---|---|---|"]
    for m, r in spent.items():
        lines.append("| %s | %.1f | %s |" % (m, r["ms"], "–" if r["mb"] is None else "%.1f" % r["mb"]))
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--groups", type=int, default=GROUPS)
    parser.add_argument("--jobs", type=int, default=1, help="processes; the numbers do not depend on it")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    spent = cost()
    summary = summarise(run(args.groups, jobs=args.jobs))
    print(json.dumps({**summary, "cost": spent}, indent=2) if args.json else markdown(summary, spent, args.groups))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
