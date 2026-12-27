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
``sentetik_ikiz_surec.csv`` the load of the machine rises and every sensor is right: the sensor twin tells them apart.

``sentetik_kesinti_referans.csv`` has seven generated sensors (``aegisflow_dr.outage_eval``). In
``sentetik_kesinti_cihaz.csv`` all seven are empty over the same records: seven findings, one shared outage.
``sentetik_baglam_referans.csv`` holds six healthy days in which temp_c follows the hour and current_a an operating mode.
In ``sentetik_baglam_ariza.csv`` temp_c reads 1.5 higher from the third day on, hidden by its daily cycle; in
``sentetik_baglam_mod.csv`` the machine only runs longer. The context profile tells them apart.
``sentetik_excel_bicimi.csv`` is a new file for the references of ``build_fix`` as Turkish Excel writes it, healthy except
for 20 readings marked NaN. Run from the repository root:
``python tools/build_demo_file.py``.
"""
import csv
import io
import math
import random
import sys
from datetime import datetime, timedelta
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


CONTEXT_GROUP = 50  # chosen by hand: the fixed checks miss the fault file and flag the mode file, so that the page shows both cases
CONTEXT_TARGETS = [ROOT / "docs" / "demo" / ("sentetik_baglam_%s.csv" % name) for name in ("referans", "ariza", "mod")]
CONTEXT_OFFSET = 1.5


def _context_file(part, days, offset_from=None, busy=0.5):
    """Five-minute readings: temp_c follows the hour of the day, current_a the operating mode, flow_lpm neither."""
    rng, begin, state = random.Random("context-demo:%d:%s" % (CONTEXT_GROUP, part)), datetime(2026, 3, 2) + timedelta(days=7 * (part != "referans")), []
    count = 288 * days
    while len(state) < count:
        state += [int(rng.random() < busy)] * rng.randint(20, 60)
    lines, noise = ["ts,temp_c,current_a,flow_lpm,state"], [0.0, 0.0, 0.0]
    for i in range(count):
        at = begin + timedelta(minutes=5 * i)
        noise = [0.8 * v + rng.gauss(0, 0.6) for v in noise]
        temp = 60 + 4 * math.sin(2 * math.pi * (at.hour + at.minute / 60 - 9) / 24) + 0.8 * noise[0]
        temp += CONTEXT_OFFSET * (offset_from is not None and i >= offset_from)
        lines.append("%s,%.3f,%.3f,%.3f,%d" % (at.isoformat(), temp, 12 + 6 * state[i] + 0.5 * noise[1], 20 + 0.4 * noise[2], state[i]))
    return ("\n".join(lines) + "\n").encode()


def build_context():
    """Six healthy days; four days with an offset that the daily cycle hides; four healthy days mostly in one mode."""
    return [_context_file("referans", 6), _context_file("ariza", 4, offset_from=576), _context_file("mod", 4, busy=0.92)]


OUTAGE_GROUP = 43  # not one of the measured groups
OUTAGE_TARGETS = [ROOT / "docs" / "demo" / ("sentetik_kesinti_%s.csv" % name) for name in ("referans", "cihaz")]


def build_outage():
    """A healthy file of seven sensors and one in which all of them stop at once."""
    sys.path.insert(0, str(ROOT / "src"))
    from aegisflow_dr import methods_eval, outage_eval
    return [methods_eval.csv_bytes(outage_eval.healthy(OUTAGE_GROUP, 0), 0),
            methods_eval.csv_bytes(outage_eval.current(OUTAGE_GROUP, "device")[0], 3)]


FIX_GROUP = 49  # not one of the measured groups
FIX_TARGETS = [ROOT / "docs" / "demo" / ("sentetik_duzeltme_%s.csv" % n) for n in ("referans_1", "referans_2", "referans_3", "yeni")]


def build_fix():
    """Three healthy files of a machine whose load moves, and one in which temp_c reads 6.46 too high from record 106 on."""
    sys.path.insert(0, str(ROOT / "src"))
    from aegisflow_dr import methods_eval
    references = methods_eval.references("coupled", FIX_GROUP)
    new = methods_eval.current("coupled", FIX_GROUP, "offset", references)[0]
    return [methods_eval.csv_bytes(columns, i) for i, columns in enumerate([*references, new])]


STYLE_TARGET = ROOT / "docs" / "demo" / "sentetik_excel_bicimi.csv"
STYLE_SENSOR, STYLE_MISSING = "pressure_kpa", 20


def build_style():
    """A healthy new file for build_fix's references as Turkish Excel would write it: semicolons, decimal commas, day first
    dates and separate date and time columns, with "NaN" for STYLE_MISSING readings of one sensor from record 201 on."""
    sys.path.insert(0, str(ROOT / "src"))
    from aegisflow_dr import methods_eval
    columns = methods_eval._healthy("coupled", FIX_GROUP, methods_eval.REFERENCES)
    rows = list(csv.reader(io.StringIO(methods_eval.csv_bytes(columns, methods_eval.REFERENCES).decode())))
    j = rows[0].index(STYLE_SENSOR)
    out = [["ts", "saat", *rows[0][1:]]]
    for number, row in enumerate(rows[1:], 1):
        if 200 < number <= 200 + STYLE_MISSING:
            row[j] = "NaN"
        moment = datetime.fromisoformat(row[0])
        out.append([moment.strftime("%d.%m.%Y"), moment.strftime("%H:%M:%S"), *(v.replace(".", ",") for v in row[1:])])
    return ("\n".join(";".join(row) for row in out) + "\n").encode()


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
                             *zip(TWIN_TARGETS, build_twin()), *zip(CONTEXT_TARGETS, build_context()),
                             *zip(OUTAGE_TARGETS, build_outage()), *zip(FIX_TARGETS, build_fix()), (STYLE_TARGET, build_style())):
        target.write_bytes(data)
        print(target.name, len(data))
