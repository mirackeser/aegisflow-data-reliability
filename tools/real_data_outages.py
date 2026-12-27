# SPDX-License-Identifier: Apache-2.0
"""Shared outages (``aegisflow_dr.outage``) on real sensor data: UCI Air Quality (dataset 360), downloaded by the user and
never committed. The windows are those of tools/real_data_segments.py: two weeks, each against the two weeks before.

* **unmodified**: the columns flagged for empty values, and how many topics are left once the columns of one outage are
  put together. There are no labels: the grouping is described, not scored;
* **planted**: one sensor, at least 90 % filled in both windows, loses 48 hours in a row. It must never be put into a
  group with others (``hidden``).

    PYTHONPATH=src python3 tools/real_data_outages.py <AirQualityUCI.csv>
"""
import json
from random import Random
import sys

from aegisflow_dr import outage
from aegisflow_dr.baseline import build_baseline
from real_data_segments import NAMES, WINDOW, load, table

GAP = 48


def filled(rows, j):
    return sum(r[j] != "" for r in rows) / len(rows)


def measure(rows):
    windows = [rows[i:i + WINDOW] for i in range(0, len(rows) - WINDOW + 1, WINDOW)]
    unmodified, planted = [], {"faults": 0, "flagged": 0, "hidden": 0}
    for k in range(1, len(windows)):
        before, now, rng = windows[k - 1], windows[k], Random(k)
        baseline = build_baseline([table(before)])
        found = outage.describe(baseline, table(now))
        cards = len(found["explained"]) + len(found["own"])
        unmodified.append({"window": k, "cards": cards, "groups": [g["sensors"] for g in found["groups"]],
                           "topics": cards - sum(len(g["sensors"]) - 1 for g in found["groups"]),
                           "events": found["event_count"]})
        for j, name in enumerate(NAMES, start=1):
            if min(filled(now, j), filled(before, j)) < 0.9:
                continue
            start = 24 + rng.randrange(WINDOW - 96)
            faulty = [r[:j] + [""] + r[j + 1:] if start <= i < start + GAP else r for i, r in enumerate(now)]
            found = outage.describe(baseline, table(faulty))
            planted["faults"] += 1
            planted["flagged"] += any(i["column"] == name for i in found["explained"] + found["own"])
            planted["hidden"] += any(name in g["sensors"] for g in found["groups"])
    return {"windows": len(unmodified), "cards": sum(u["cards"] for u in unmodified),
            "topics": sum(u["topics"] for u in unmodified), "with_event": sum(u["events"] > 0 for u in unmodified),
            "grouped": sum(bool(u["groups"]) for u in unmodified), "planted": planted, "unmodified": unmodified}


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: PYTHONPATH=src python3 tools/real_data_outages.py <AirQualityUCI.csv>")
    print(json.dumps(measure(load(sys.argv[1]))))
