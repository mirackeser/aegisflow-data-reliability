# SPDX-License-Identifier: Apache-2.0
"""Write the synthetic new file for the five-minute demo in ``docs/demo.md``.

It starts from the generated ``apps/local/examples/healthy.csv`` (synthetic, not plant data), records every
``pressure_kpa`` value 10 times too large (a unit error) and puts three large spikes into ``flow_lpm``. The demo compares
it with ``apps/local/examples/reference.csv``. Run from the repository root: ``python tools/build_demo_file.py``.
"""
import csv
import io
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "apps" / "local" / "examples" / "healthy.csv"
TARGET = ROOT / "docs" / "demo" / "sentetik_yeni_dosya.csv"
UNIT_COLUMN, UNIT_FACTOR = "pressure_kpa", 10
SPIKE_COLUMN, SPIKES = "flow_lpm", {80: "48.000", 170: "52.500", 310: "45.000"}  # data row index: value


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


if __name__ == "__main__":
    TARGET.parent.mkdir(exist_ok=True)
    data = build()
    TARGET.write_bytes(data)
    print(TARGET.name, len(data))
