# SPDX-License-Identifier: Apache-2.0
"""Write the synthetic sensor example files shown on the workbench's analysis page.

Every file comes from ``aegisflow_dr.hypotheses_eval.scenario`` for one fixed group: generated data, not plant data.
``reference.csv`` is the scenario's first reference batch; each other file is one injected change (or none). Run from
the repository root with the package importable: ``python tools/build_sensor_examples.py``.
"""
from pathlib import Path

from aegisflow_dr.hypotheses_eval import scenario

GROUP = 1000  # outside every evaluation corpus
AS_OF = "2026-01-02T02:40:00"
FILES = {"unit_error.csv": "unit_change", "calibration_offset.csv": "calibration_offset",
         "missing_values.csv": "field_outage", "missing_rows.csv": "partial_load", "healthy.csv": "clean"}
TARGET = Path(__file__).resolve().parents[1] / "apps" / "local" / "examples"


def build():
    """The example files by name, as bytes."""
    files = {}
    for name, kind in FILES.items():
        references, current, as_of, _ = scenario(GROUP, kind)
        if as_of != AS_OF:
            raise ValueError("unexpected as_of for %s" % kind)
        files.setdefault("reference.csv", references[0])
        files[name] = current
    return files


if __name__ == "__main__":
    TARGET.mkdir(exist_ok=True)
    for name, data in build().items():
        (TARGET / name).write_bytes(data)
        print(name, len(data))
