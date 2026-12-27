# SPDX-License-Identifier: Apache-2.0
"""Write the synthetic new file for the five-minute demo in ``docs/demo.md``.

It starts from the generated ``apps/local/examples/healthy.csv`` (synthetic, not plant data), records every
``pressure_kpa`` value 10 times too large (a unit error) and puts three large spikes into ``flow_lpm``. The demo compares
it with ``apps/local/examples/reference.csv``. A second file, ``sentetik_ara_kayma.csv``, adds 1.5 °C to ``temp_c``
from the 201st record on (a calibration offset that starts inside the file), for the change point step of
``docs/final/DEMO_GUIDE.md``. A third pair, ``sentetik_iliskili_referans.csv`` and ``sentetik_saat_kaymasi.csv``, has
two related sensors (pressure follows flow); in the new file the pressure sensor's clock is 4 records behind, which the
fixed checks cannot see and the cross-sensor lag check (A21) can. Six weekly files, ``sentetik_hafta_1.csv`` to
``sentetik_hafta_6.csv``, are the healthy file with temp_c moved 0.1, 0.4, 0.7, 1.0, 1.25 and 1.5 reference standard
deviations from the reference mean: analysed in order, the History page shows a slow drift across files after the
third, and from the fifth on where it is heading; the sixth tests that projection. ``sentetik_sogutma_referans.csv``
and ``sentetik_sogutma_yeni.csv`` are a generated cooling loop (``aegisflow_dr.rules_eval``) where, in the new file, the
flow follows the pump 12 records late from one pump start on: a declared process rule names it.
``sentetik_ikiz_referans.csv`` is a generated machine (``aegisflow_dr.twin_eval``) with two new files: in
``sentetik_ikiz_ariza.csv`` temp_c alone reads half a standard deviation high from record 183 on, in
``sentetik_ikiz_surec.csv`` the load of the machine rises and every sensor is right: the sensor twin tells them apart. Run from the repository
root:
``python tools/build_demo_file.py``.
"""
import csv
import io
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "apps" / "local" / "examples" / "healthy.csv"
TARGET = ROOT / "docs" / "demo" / "sentetik_yeni_dosya.csv"
UNIT_COLUMN, UNIT_FACTOR = "pressure_kpa", 10
SPIKE_COLUMN, SPIKES = "flow_lpm", {80: "48.000", 170: "52.500", 310: "45.000"}  # data row index: value
OFFSET_TARGET = ROOT / "docs" / "demo" / "sentetik_ara_kayma.csv"
OFFSET_COLUMN, OFFSET_FROM, OFFSET = "temp_c", 200, 1.5  # data row index of the first shifted record


def build():
    """The demo file as bytes."""
    rows = list(csv.reader(io.StringIO(SOURCE.read_text(encoding="utf-8"))))
    header, body = rows[0], rows[1:]
    unit, spike = header.index(UNIT_COLUMN), header.index(SPIKE_COLUMN)
    for index, row in enumerate(body):
        row[unit] = "%.3f" % (float(row[unit]) * UNIT_FACTOR)
        if index in SPIKES:
            row[spike] = SPIKES[index]
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows([header, *body])
    return out.getvalue().encode("utf-8")


RELATED_REFERENCE = ROOT / "docs" / "demo" / "sentetik_iliskili_referans.csv"
RELATED_SHIFTED = ROOT / "docs" / "demo" / "sentetik_saat_kaymasi.csv"
RELATED_ROWS, CLOCK_LAG = 400, 4


def _related(seed, lag, day):
    """Hourly flow with a daily cycle, pressure following it ``lag`` records late, and an unrelated temperature."""
    rng = random.Random(seed)
    flow, level = [], 0.0
    for i in range(RELATED_ROWS + 20):
        level = 0.8 * level + rng.gauss(0, 0.6)
        flow.append(5 + 1.5 * math.sin(2 * math.pi * i / 24) + level)
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["ts", "flow_lpm", "pressure_kpa", "temp_c"])
    for i in range(RELATED_ROWS):
        stamp = "2026-0%d-%02dT%02d:00:00" % (1 + day // 28, 1 + (day + i // 24) % 28, i % 24)
        writer.writerow([stamp, "%.3f" % flow[i + 20], "%.3f" % (95 + 0.8 * flow[i + 20 - lag] + rng.gauss(0, 0.15)),
                         "%.3f" % (21 + rng.gauss(0, 0.4))])
    return out.getvalue().encode("utf-8")


def build_related():
    """(reference, new file) bytes of the clock-shift demo."""
    return _related(20261228, 0, 0), _related(20261229, CLOCK_LAG, 28)


REFERENCE = ROOT / "apps" / "local" / "examples" / "reference.csv"
WEEKS = (0.1, 0.4, 0.7, 1.0, 1.25, 1.5)  # temp_c distance from the reference mean, in reference (population) standard deviations
WEEK_TARGETS = [ROOT / "docs" / "demo" / ("sentetik_hafta_%d.csv" % (i + 1)) for i in range(len(WEEKS))]


def _mean_sd(rows, j):
    values = [float(r[j]) for r in rows]
    mean = sum(values) / len(values)
    return mean, (sum((v - mean) ** 2 for v in values) / len(values)) ** 0.5


def build_weeks():
    """The weekly files as bytes, oldest first."""
    ref = list(csv.reader(io.StringIO(REFERENCE.read_text(encoding="utf-8"))))
    rows = list(csv.reader(io.StringIO(SOURCE.read_text(encoding="utf-8"))))
    j = rows[0].index(OFFSET_COLUMN)
    ref_mean, ref_sd = _mean_sd(ref[1:], j)
    own = _mean_sd(rows[1:], j)[0]
    out = []
    for week in WEEKS:
        add = ref_mean + week * ref_sd - own
        buffer = io.StringIO()
        writer = csv.writer(buffer, lineterminator="\n")
        writer.writerow(rows[0])
        for row in rows[1:]:
            writer.writerow(row[:j] + ["%.3f" % (float(row[j]) + add)] + row[j + 1:])
        out.append(buffer.getvalue().encode("utf-8"))
    return out


COOLING_GROUP = 3  # not one of the measured groups; the first where no per-sensor layer flags the late flow
COOLING_TARGETS = [ROOT / "docs" / "demo" / name for name in ("sentetik_sogutma_referans.csv", "sentetik_sogutma_yeni.csv")]


def build_cooling():
    """The cooling loop's reference file and its new file with a valve that opens late."""
    sys.path.insert(0, str(ROOT / "src"))
    from aegisflow_dr import rules_eval
    return [rules_eval.csv_bytes(rules_eval.series(COOLING_GROUP, variant, file)[0])
            for variant, file in (("clean", 0), ("slow_valve", 1))]


TWIN_GROUP = 43  # not one of the measured groups; the first where no check of a single sensor flags the offset
TWIN_TARGETS = [ROOT / "docs" / "demo" / ("sentetik_ikiz_%s.csv" % name) for name in ("referans", "ariza", "surec")]


def build_twin():
    """The machine's reference file, a file with a faulty sensor and a file with a real process change."""
    sys.path.insert(0, str(ROOT / "src"))
    from aegisflow_dr import twin_eval
    return [twin_eval.csv_bytes(twin_eval.values(TWIN_GROUP, variant)[0], file)
            for variant, file in (("reference", 0), ("offset_0.5", 1), ("process", 1))]


def build_offset():
    """The mid-file offset demo file as bytes."""
    rows = list(csv.reader(io.StringIO(SOURCE.read_text(encoding="utf-8"))))
    header, body = rows[0], rows[1:]
    j = header.index(OFFSET_COLUMN)
    for index, row in enumerate(body):
        if index >= OFFSET_FROM and row[j] != "":
            row[j] = "%.3f" % (float(row[j]) + OFFSET)
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows([header, *body])
    return out.getvalue().encode("utf-8")


if __name__ == "__main__":
    TARGET.parent.mkdir(exist_ok=True)
    reference, shifted = build_related()
    for target, data in ((TARGET, build()), (OFFSET_TARGET, build_offset()), (RELATED_REFERENCE, reference),
                         (RELATED_SHIFTED, shifted), *zip(WEEK_TARGETS, build_weeks()), *zip(COOLING_TARGETS, build_cooling()),
                             *zip(TWIN_TARGETS, build_twin())):
        target.write_bytes(data)
        print(target.name, len(data))
