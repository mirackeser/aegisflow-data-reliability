# SPDX-License-Identifier: Apache-2.0
"""The sensor dictionary: a plain name and a unit for column names such as ``TT101_PV``.

The page shows "Line 1 temperature (°C)" wherever the column would appear: findings, charts, history, comparison and
reports. It changes only what is displayed: the engine, the saved analyses and the CSV export keep the column names
of the files. The dictionary is kept in ``labels.json`` in the state directory (owner-only, atomic writes) and is
moved aside if it cannot be read, as the other stores are. Saving replaces the given columns only; an entry with an
empty name and unit is removed.

An entry may also carry the sensor's physical limits (``min`` and ``max``, for example a flow that cannot be negative)
and, for a time column, the expected sampling interval in seconds (``interval``). The analysis page counts readings
outside the limits, and a file whose typical interval differs from the expected one, as problems in the file; they never
change the engine's checks. Together the entries form a sensor card: name, unit, limits and sampling interval.

An entry may also carry declared process rules (``rules``, see ``aegisflow_dr.relations``): this sensor at most another
(``at_most``), inside a range (``range``) or changing at most so much per record (``rate``), each with an optional
operating condition, moving with another in a stated direction (``moves_with``), or answered by another within a number
of records (``responds``). They are a person's statement about the process, checked as such and kept apart from the
relations the references show.
"""
import math
import json
import os
from pathlib import Path
from threading import Lock

from aegisflow_dr.pipeline import InputRejected
from aegisflow_dr.relations import rule as relation_rule

FILE, REJECTED, FORMAT = "labels.json", "labels.rejected.json", "1"
MAX_LABELS, MAX_COLUMN_CHARS, MAX_LABEL_CHARS, MAX_UNIT_CHARS = 500, 120, 80, 20
MAX_INTERVAL = 31_536_000  # a year in seconds
MAX_RULES_PER_SENSOR = 10


def _text(value, limit, what, *, required=False):
    if type(value) is not str:
        raise InputRejected("The %s must be text" % what)
    cleaned = "".join(c for c in value if c.isprintable() and c not in "<>").strip()
    if len(cleaned) > limit:
        raise InputRejected("The %s is longer than %d characters" % (what, limit))
    if required and not cleaned:
        raise InputRejected("The %s needs at least one visible character" % what)
    return cleaned


class LabelStore:
    def __init__(self, directory):
        self.path = Path(directory) / FILE
        self.lock, self.rejected_on_load, self.labels = Lock(), False, {}
        if self.path.exists():
            try:
                self.labels = self._parse(json.loads(self.path.read_text("utf-8")))
            except (InputRejected, ValueError, TypeError, KeyError, OSError, RecursionError):
                os.replace(self.path, self.path.with_name(REJECTED))
                self.rejected_on_load, self.labels = True, {}

    @staticmethod
    def _entry(column, item):
        if type(item) is not dict or not set(item) <= {"label", "unit", "min", "max", "interval", "rules"}:
            raise InputRejected("A sensor entry has a label, a unit, optional physical limits, a sampling interval and rules")
        entry = {"label": _text(item.get("label", ""), MAX_LABEL_CHARS, "label"),
                 "unit": _text(item.get("unit", ""), MAX_UNIT_CHARS, "unit")}
        for key in ("min", "max"):
            value = item.get(key)
            if value is not None:
                if type(value) not in (int, float) or not math.isfinite(value) or abs(value) > 1e15:
                    raise InputRejected("A physical limit must be a finite number")
                entry[key] = value
        if entry.get("min") is not None and entry.get("max") is not None and entry["min"] > entry["max"]:
            raise InputRejected("The lower physical limit is above the upper one")
        interval = item.get("interval")
        if interval is not None:
            if type(interval) not in (int, float) or not math.isfinite(interval) or not 0 < interval <= MAX_INTERVAL:
                raise InputRejected("The sampling interval must be a number of seconds above 0 and at most a year")
            entry["interval"] = interval
        name = _text(column, MAX_COLUMN_CHARS, "column name", required=True)
        rules = item.get("rules")
        if rules is not None:
            if type(rules) is not list or len(rules) > MAX_RULES_PER_SENSOR:
                raise InputRejected("A sensor has at most %d rules" % MAX_RULES_PER_SENSOR)
            checked = []
            for rule in rules:
                rule = relation_rule(name, rule)
                if rule not in checked:  # the same rule twice would show, and count, the same finding twice
                    checked.append(rule)
            if checked:
                entry["rules"] = [{k: v for k, v in r.items() if k != "sensor"} for r in checked]
        return name, entry

    @classmethod
    def _parse(cls, data):
        if type(data) is not dict or set(data) != {"format_version", "labels"} or data["format_version"] != FORMAT \
                or type(data["labels"]) is not dict or len(data["labels"]) > MAX_LABELS:
            raise ValueError("Sensor dictionary is malformed")
        return dict(cls._entry(column, item) for column, item in data["labels"].items())

    def overview(self):
        with self.lock:
            return {"labels": dict(sorted(self.labels.items())), "limit": MAX_LABELS, "rejected_on_load": self.rejected_on_load}

    def save(self, request):
        if type(request) is not dict or set(request) != {"labels"} or type(request["labels"]) is not dict \
                or not 1 <= len(request["labels"]) <= MAX_LABELS:
            raise InputRejected("Send the sensors to name as labels: {column: {label, unit, min, max, interval}}")
        changes = dict(self._entry(column, item) for column, item in request["labels"].items())
        with self.lock:
            labels = {**self.labels, **changes}
            labels = {column: item for column, item in labels.items() if any(v not in ("", None) for v in item.values())}
            if len(labels) > MAX_LABELS:
                raise InputRejected("The dictionary holds at most %d sensors" % MAX_LABELS)
            temporary = self.path.with_suffix(".next")
            descriptor = os.open(temporary, os.O_CREAT | os.O_TRUNC | os.O_WRONLY, 0o600)
            with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                json.dump({"format_version": FORMAT, "labels": labels}, stream, ensure_ascii=False, separators=(",", ":"))
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
            self.labels = labels
        return self.overview()
