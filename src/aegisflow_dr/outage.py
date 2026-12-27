# SPDX-License-Identifier: Apache-2.0
"""Sensors that went silent at the same time: one outage, not one fault per sensor.

``baseline.compare`` (``empty_rate_change``) and ``profiling`` (``empty_rate``) judge each column alone. When a device, a
cable or a gateway stops, every sensor behind it gets its own finding. This module looks at *when* the values are missing:

- a **silence** is a run of at least ``MIN_RUN`` empty records of one column that does not cover the whole file;
- an **event** is a set of two or more columns whose silences begin and end together, each within ``TOLERANCE`` records
  of the first one. ``scope`` is ``all`` when every column that reports at all is part of it, else ``some``;
- a flagged column is **explained** when both empty-value rules would pass without the records of its events. A column
  that is still flagged without them has a loss of its own and stays apart (``own``).

Nothing is removed from the findings. The event says that the sensors share the time of the loss, which points to
something they share. It does not say what that is, and it does not say that the values are not needed.
"""
from .baseline import empty_rose
from .pipeline import InputRejected
from .profiling import EMPTY_RATE, kind_of, parse_timestamp, read_table

VERSION = "outage-v1"
MIN_RUN, TOLERANCE, MAX_EVENTS = 5, 1, 20  # with 3, values lost at random coincide too often (outage_eval)
STATEMENT = ("Sensors whose values are missing over the same records. That points to something they share, such as a "
             "device, a cable or a connection. It does not say which.")


def _silences(empty):
    """[(first, last)] zero-based runs of at least MIN_RUN empty records, without a run over the whole file."""
    runs, start = [], None
    for i, gone in enumerate(empty + [False]):
        if gone and start is None:
            start = i
        elif not gone and start is not None:
            if i - start >= MIN_RUN and i - start < len(empty):
                runs.append((start, i - 1))
            start = None
    return runs


def _events(silences):
    """[(first, last, {column: (first, last)})]: silences that begin and end together, in order of time."""
    pending = sorted((first, last, column) for column, runs in silences.items() for first, last in runs)
    events = []
    while pending:
        first, last, column = pending.pop(0)
        members = {column: (first, last)}
        for item in list(pending):
            if item[0] > first + TOLERANCE:
                break
            if item[2] not in members and abs(item[1] - last) <= TOLERANCE:
                members[item[2]] = item[:2]
                pending.remove(item)
        if len(members) > 1:
            events.append((min(a for a, _ in members.values()), max(b for _, b in members.values()), members))
    return events


def _flagged(empty, base_share):
    """The empty-value rules that this column breaks: those of ``baseline`` and ``profiling``."""
    share = sum(empty) / len(empty)
    return [check for check, broken in (("empty_rate_change", empty_rose(base_share, sum(empty), len(empty))),
                                        ("empty_rate", share > EMPTY_RATE)) if broken]


def describe(baseline, payload):
    """The shared outages of ``payload`` and which columns flagged for empty values they explain."""
    if type(baseline) is not dict or type(baseline.get("empty_share")) is not dict:
        raise InputRejected("The outage check needs a baseline")
    header, rows = read_table(payload)
    clock = baseline["time_column"]
    empty = {name: [kind_of(row[j]) == "empty" for row in rows] for j, name in enumerate(header)
             if name in baseline["empty_share"] and name != clock}
    silences = {name: _silences(marks) for name, marks in empty.items()}
    events = _events(silences)
    reporting = {name for name, marks in empty.items() if not all(marks)}

    def stamp(i):
        found = parse_timestamp(rows[i][header.index(clock)].strip()) if clock in header else None
        return found.isoformat() if found else None

    explained, own = [], []
    for name in sorted(empty):
        base = baseline["empty_share"][name]
        checks = _flagged(empty[name], base)
        if not checks:
            continue
        shared = {i for _, _, members in events if name in members for i in range(members[name][0], members[name][1] + 1)}
        left = [gone for i, gone in enumerate(empty[name]) if i not in shared]
        item = {"column": name, "checks": checks, "empty": sum(empty[name]), "shared": len(shared)}
        (explained if shared and not _flagged(left, base) else own).append(item)
    found = {"version": VERSION, "statement": STATEMENT, "min_run": MIN_RUN, "tolerance": TOLERANCE,
             "sensors": len(empty), "event_count": len(events),
             "events": [{"first_record": first + 1, "last_record": last + 1, "from": stamp(first), "to": stamp(last),
                         "sensors": sorted(members), "scope": "all" if set(members) == reporting else "some"}
                        for first, last, members in events[:MAX_EVENTS]],
             "explained": explained, "own": own}
    found["groups"] = [{"sensors": together, "events": [i for i, e in enumerate(found["events"]) if set(together) <= set(e["sensors"])]}
                       for together in groups(found)]
    return found


def groups(described):
    """The flagged columns that share an outage: ``[[column, ...]]``, two or more in each, every column once."""
    left, out = {item["column"] for item in described["explained"]}, []
    for event in sorted(described["events"], key=lambda e: (e["first_record"] - e["last_record"], e["first_record"])):
        together = sorted(left & set(event["sensors"]))
        if len(together) > 1:
            out.append(together)
            left -= set(together)
    return out
