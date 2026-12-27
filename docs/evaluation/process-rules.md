# Process rules: what a person who knows the process adds

Some faults keep every sensor inside its usual range. Flow of 2 is normal while a pump starts, but not while it is off.
A person who knows the process can state that; the data alone often cannot. Module B of the 2.0 plan lets the sensor
dictionary carry such statements (`aegisflow_dr.relations`). No rule about industrial physics is built in: without a
declared rule nothing here is checked.

## The rules

| Kind | Meaning | Operating mode |
|---|---|---|
| `at_most` | one sensor is at most another plus a margin | optional |
| `range` | a sensor stays between two values, or on one side of one | optional |
| `rate` | a sensor changes by at most so much from one record to the next | optional |
| `moves_with` | two sensors move the same or the opposite way | – |
| `responds` | when one sensor rises, another must rise or fall by so much within a number of records | – |

An operating mode is "while another sensor is above or below a value", with an optional settling time: that many records
after the mode starts are not judged. A step across a gap in the time column is not judged by `rate`. A rise near the end
of the file, or with too few readings around it, is left undecided by `responds`.

## What the page says

The relation evidence keeps five things apart: an inferred relation that broke, a **physical rule**, a **timing rule**, a
**declared relation**, and **not enough evidence** (a sensor of the rule is missing, or the mode never occurred). Statistical
findings of a single sensor stay in their own cards. Every broken rule shows how many records were checked, how many
broke it, where, and by how much.

A broken rule counts as a problem in the result, like a reading outside a physical limit. If the reference files break the
rule too, it is not counted: the page asks the person to review the rule.

## Measurement

Measured on 2026-12-27. Module: [`aegisflow_dr.rules_eval`](../../src/aegisflow_dr/rules_eval.py), tests:
`tests/test_relations.py` and `tests/test_rules_eval.py`.

```bash
PYTHONPATH=src python3 -m aegisflow_dr.rules_eval
```

40 generated cooling loops (groups 1240–1279), each with a pump that switches, a flow and a slow temperature, 400 records
per file. The faults keep the values inside the range the sensor has anyway. Four rules were fixed before the measurement.

| Variant | Per-sensor layers, faulty sensor | Same sensor, clean files | Inferred relations | Declared rules | Range / rate / response rule broken | First record named minus true start (median, range) |
|---|---|---|---|---|---|---|
| clean | – | 19/40 [33–62%] | 0/40 [0–9%] | 0/40 [0–9%] | 0 / 0 / 0 | – |
| leak | 37/40 [80–97%] | 14/40 [22–50%] | 0/40 [0–9%] | 40/40 [91–100%] | 40 / 0 / 33 | 6 (6 to 6) |
| slow_valve | 12/40 [18–45%] | 14/40 [22–50%] | 40/40 [91–100%] | 40/40 [91–100%] | 40 / 0 / 40 | 0 (0 to 0) |
| dead_start | 15/40 [24–53%] | 14/40 [22–50%] | 40/40 [91–100%] | 40/40 [91–100%] | 40 / 0 / 40 | 0 (0 to 0) |
| jump | 40/40 [91–100%] | 12/40 [18–45%] | 0/40 [0–9%] | 40/40 [91–100%] | 0 / 40 / 0 | 0 (0 to 0) |

Rules with deliberately wrong limits that the page asks to review: 120/120 [97–100%].

The variants:

- *leak*: from a pump stop on, flow stays at 2 while the pump is off.
- *slow_valve*: from a pump start on, flow follows 12 records late.
- *dead_start*: at one pump start there is no flow.
- *jump*: temperature reads 3 off for 6 records.

What it shows:

- **The rules found every fault and raised nothing on the 40 clean files.**
- **The leak is where they add most.** The inferred relations saw it in none of 40 files, because pump and flow still move
  together. The per-sensor layers flagged flow in 37 of 40, but they also flagged it in 14 of 40 clean files.
- **For a late or missing response the inferred relation is enough to notice.** The rule adds which start it was, and how
  many records late.
- **A short jump needs no rule.** The per-sensor checks found all 40.
- **A process that switches makes the per-sensor layers noisy**: 19 of 40 clean files had at least one finding.

## The first run

The first run (groups 1200–1239) counted any per-sensor finding on any sensor. The reference has the same level shifts at
every pump change, so all 40 clean files were flagged and the per-sensor column meant nothing. One of the deliberately
wrong rules was also not wrong. Both were corrected, and the table comes from new groups. No rule, limit or threshold was
changed.

## Limits

- The rules and the process were written by the same authors. This shows what right rules can add, not how often people
  write right ones.
- Generated data only. No real process with declared rules has been measured.
- `responds` looks at rises only. For a fall, declare the rule on a sensor that rises.
- The demo files `docs/demo/sentetik_sogutma_referans.csv` and `sentetik_sogutma_yeni.csv` come from the same generator
  (group 3, not part of the measurement), chosen because no single-sensor check flags them.
