# When only the relation between two sensors changes

The window relation check (`aegisflow_dr.relations`) looks for one kind of fault: two sensors that moved together in
the references stop doing so in the new file. This page measures it against the checks that were already there, on
generated files where the expected answer is known.

Measured on 2026-12-26. Module: [`aegisflow_dr.relations_eval`](../../src/aegisflow_dr/relations_eval.py), test:
`tests/test_relations_eval.py`.

```bash
PYTHONPATH=src python3 -m aegisflow_dr.relations_eval --seed 20261228 --json > relations.json
PYTHONPATH=src python3 -m aegisflow_dr.relations_eval --seed 40000000
```

## Set-up

- **Files.** 40 groups per seed. A group is one process: `temp_c` is a wave with a period of 60–140 records plus noise,
  `pressure_kpa` follows temp, `flow_lpm` is unrelated noise. One reference file and six new files of 400 records.
- **Variants.**
  - `clean` is a new file of the same process, so any finding on it is a false alarm.
  - `decouple_all` breaks the relation from record 1; `decouple_late` breaks it from a record between 101 and 300. After
    the break, pressure follows another temperature wave of the same height, 1.618 times longer, at a random phase.
  - `lag_3`, `lag_8` and `lag_20` record pressure 3, 8 or 20 records late, a clock shift of one sensor.
- **Detectors.**
  - *Per-sensor layers*: the reference comparison, the in-file checks and the change points (A20) on temp or pressure,
    as in the [layer benchmark](layer-benchmark.md).
  - *A21 whole file*: correlation moved by 0.3 or more.
  - *A21 lag search*: `timing_shift`.
  - *Window relations*: the new check. It looks at 60-record windows. A relation counts as broken only where its
    correlation leaves the whole reference band, is at least 0.3 from the reference median, and stays so for two
    windows.
- **Thresholds** were written in the modules before this measurement and were not changed.
- **One change to the files.** The first version of the files used the same wave period after the break, with a random
  phase. A small phase difference then keeps the relation, so the expected answer was not clear. It was replaced with
  the longer period after a five-group trial and before the measurement.

## Results

Seed 20261228, 40 files per row, Wilson 95% interval:

| Variant | Per-sensor layers | A21 whole file | A21 lag search | Window relations |
|---|---|---|---|---|
| clean (false alarms) | 1/40 [0–13%] | 0/40 [0–9%] | 0/40 [0–9%] | **0/40 [0–9%]** |
| decouple_all | 30/40 [60–86%] | 40/40 [91–100%] | 2/40 [1–16%] | 40/40 [91–100%] |
| decouple_late | 40/40 [91–100%] | 30/40 [60–86%] | 0/40 [0–9%] | **37/40 [80–97%]** |
| lag_3 | 0/40 | 0/40 | 0/40 | 0/40 |
| lag_8 | 0/40 | 0/40 | **40/40 [91–100%]** | 10/40 [14–40%] |
| lag_20 | 1/40 | 40/40 | 40/40 | 37/40 [80–97%] |

Seed 40000000 gives the same picture:

- false alarms: 0/40 for the window check and 0/40 for the per-sensor layers;
- `decouple_all`: 40/40; `decouple_late`: 40/40, against 31/40 for the whole-file rule;
- `lag_8`: lag search 39/40, windows 12/40; `lag_20`: windows 37/40.

| Measure | Seed 20261228 | Seed 40000000 |
|---|---|---|
| Faults found by any detector | 160/200 | 160/200 |
| … without the window check | 160/200 | 160/200 |
| Found by windows, missed by the whole-file rule | 17 | 18 |
| Found by the whole-file rule, missed by windows | 3 | 3 |
| Findings on unrelated pairs (temp–flow, pressure–flow) | 0 | 0 |
| `decouple_late`: first record named minus true start, median | −14 records | −15 records |
| same, 95th percentile of the distance | 105 records | 59 records |

## What this shows

- The window check **adds no faults** to what all detectors together already find: 160 of 200 in both seeds. A late
  break also makes a jump in pressure that the change point layer sees.
- What it adds is **where**. It names the records in which the relation is broken. A late break is named about 14
  records before its start (a window that already contains part of the break), and sometimes much later (up to 148
  records). Within a single file, it finds 17–18 breaks that the whole-file rule misses, because a late break dilutes
  the whole-file correlation.
- **No false alarm** on 80 unmodified files and no finding on 480 unrelated pairs.
- **A clock shift is the lag search's job.** At 8 records it finds 79 of 80 and the windows 22 of 80. No detector finds a
  3-record shift with these wave periods. This is stated in `docs/final/KNOWN_LIMITATIONS.md`.

Declared rules (a sensor at most another, two sensors moving the same or opposite way) are tested in
`tests/test_relations.py`. They are not part of this measurement: a declared rule is a person's statement, and whether
it holds depends on the process, not on a generator written by the authors.
