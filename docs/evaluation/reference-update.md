# Updating the reference after a real process change

The reference files describe the plant as it was. When the process really changes (a new operating point, a slow
change of the process), every new file differs from the reference and the page keeps reporting the same difference.
Module E of the 2.0 plan adds an update that a person proposes and saves, and that is never applied by itself
(`aegisflow_dr.adaptive`).

When a person marks a result a **false alarm**, the page offers a new reference set, in one of two ways:

- **Add this file**: the reference files and this one, at most five, the oldest dropping out;
- **New operating point**: this file alone.

Before it can be saved, the server checks the proposal three ways:

| Check | Blocks the proposal when |
|---|---|
| The file itself (`profiling.profile_csv`) | the file has a problem of its own: flat line, spikes, repeated rows… |
| How far the reference moves | in "add" mode, a sensor's reference mean would move by more than 1.0 standard deviation of the current reference |
| Test faults | the new reference would not flag a copy of the file with a fault written into one sensor: values ten times larger from the middle of the file on, or every value raised by 1.5 standard deviations |

A proposal that passes is saved only when the person saves it, under a new name. The server refuses a name that
exists, so the set the analysis used stays as it was.

Measured on 2026-12-27. Module: [`aegisflow_dr.adaptive_eval`](../../src/aegisflow_dr/adaptive_eval.py),
tests: `tests/test_adaptive.py` and `tests/test_adaptive_eval.py`.

```bash
PYTHONPATH=src python3 -m aegisflow_dr.adaptive_eval
```

## Setup

40 generated processes (groups 1000–1039), each cut into ten files of 400 records. Files 0–2 are the first reference;
files 3–9 are new. From file 3 on, `temp_c` really changes, with no fault:

- **step**: up by 1.5 standard deviations once, and it stays there;
- **drift**: up by 0.5 standard deviations more in every file;
- **none**: no change, as a control.

Three ways of keeping the reference over the same files:

- **fixed**: the first reference is kept;
- **add** and **new operating point**: when a file has a finding, a simulated person who knows nothing is broken marks
  it a false alarm. The proposal of that mode is saved if it passes.

For every file and every way, two faulty copies are also compared with the reference that way holds at that point:
`pressure_kpa` ten times larger from the middle on, and `flow_lpm` raised by 1.5 standard deviations.

The settings, the fault sizes, the 1.0 limit and the group range were fixed before the measurement. A first trial on
two groups (1000–1001) had only "fixed" and "add". It showed that adding helps after a step only once the old files
have left the set. "New operating point" and the "none" control were added then, and the full run was made after that.

## Results

| Setting / way | False alarms in files 3–9 | Per file, 3 to 9 | Unit errors found | Offsets found |
|---|---|---|---|---|
| none / fixed | 0/280 (0%, [0, 1.4]) | 0 0 0 0 0 0 0 | 280/280 | 280/280 |
| none / add | 0/280 | 0 0 0 0 0 0 0 | 280/280 | 280/280 |
| none / new operating point | 0/280 | 0 0 0 0 0 0 0 | 280/280 | 280/280 |
| step / fixed | 280/280 (100%, [98.7, 100]) | 40 40 40 40 40 40 40 | 280/280 | 280/280 |
| step / add | 184/280 (65.7%, [60.0, 71.0]) | 40 40 40 40 16 4 4 | 280/280 | 280/280 |
| step / new operating point | 41/280 (14.6%, [11.0, 19.3]) | 40 1 0 0 0 0 0 | 280/280 | 280/280 |
| drift / fixed | 278/280 (99.3%, [97.4, 99.8]) | 38 40 40 40 40 40 40 | 280/280 | 280/280 |
| drift / add | 278/280 (99.3%, [97.4, 99.8]) | 38 40 40 40 40 40 40 | 280/280 | 280/280 |
| drift / new operating point | 266/280 (95.0%, [91.8, 97.0]) | 38 37 36 40 38 38 39 | 280/280 | 280/280 |

What it shows:

- **After a step**, one saved "new operating point" removes the repeated report. The only false alarm left in 40
  groups was in file 4; every group still had its first report at file 3, which is the report that leads the person
  to judge the change. "Add" helps only once the old files leave the set: the reports fall from file 7 on, and four
  groups still report at file 9.
- **During a drift**, no update helps: each new file is 0.5 standard deviations away from the one before it, and the
  check still flags that. A process that keeps moving is shown better by the drift evidence across files (Section 4 of
  the demo guide) than by updating the reference.
- **Faults are still found**: with every way and setting, the unit errors and the offsets on the other sensors were
  all found (280/280 each).

## When the person is wrong

The same faulty copies (and a third, `temp_c` stuck from the middle of the file on) were marked false alarms against
the first reference, as a person who judged wrongly would, and the "add" proposal was checked:

| Wrongly judged fault | Proposal blocked | Why |
|---|---|---|
| Unit error | 840/840 (100%, [99.5, 100]) | problem in the file 840, large move 840 |
| Stuck sensor | 840/840 (100%, [99.5, 100]) | problem in the file 840, large move 8 |
| Offset of 1.5 standard deviations | 12/840 (1.4%, [0.8, 2.5]) | problem in the file 12 |

A unit error or a stuck sensor cannot enter the reference through this panel. An offset this small can: it looks
like a process change, and the checks cannot tell the two apart. The person's verdict is what keeps it out.

## Limits

- Generated series with one changing sensor, faults written by the same authors.
- The checks look at one file at a time. Several small offsets saved one after another could move the reference
  further than one file would.
- What a saved set changes is not measured over a long period, and the reference is not updated by itself at any point.
