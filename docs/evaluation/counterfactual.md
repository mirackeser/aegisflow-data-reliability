# Without which records would the distribution check pass?

A distribution shift says that a sensor's values in the new file differ from the reference. It does not say whether
the whole file differs or only part of it. The page now answers that with the check's own rule, on parts of the file
(`aegisflow_dr.counterfactual`).

The change point of the same sensor splits its values into the part before the split and the part from it on. The
same PSI rule is applied to each part on its own: same bins, smoothing, threshold 0.25 and at least 150 values. The
card of the finding then says one of:

| Outcome | Before the split | From the split on | What the card says |
|---|---|---|---|
| `from_split` | passes | does not pass | without the records from the split on, the check would pass |
| `until_split` | does not pass | passes | only the records before the split differ |
| `throughout` | does not pass | does not pass | the whole file differs; leaving out either part would not help |
| `neither_part` | passes | passes | only the file as a whole is over the threshold |
| `short_part` | fewer than 150 values on one side | | too short to check |
| `no_change_point` | no strong change point on the sensor | | the shift does not start at a clear record |

This is a counterfactual on the data, not on the process. It says what the check finds without some records. It does
not say what the sensor should have measured, or why it changed. It has no threshold of its own.

Measured on 2026-12-26. Module: [`aegisflow_dr.counterfactual_eval`](../../src/aegisflow_dr/counterfactual_eval.py),
tests: `tests/test_counterfactual.py` and `tests/test_counterfactual_eval.py`.

```bash
PYTHONPATH=src python3 -m aegisflow_dr.counterfactual_eval
PYTHONPATH=src python3 -m aegisflow_dr.counterfactual_eval --first 700
```

## Set-up

- **Files.** The generator of the baseline evaluation, in groups 600–639 and 700–739, which no other measurement uses.
  Each group has three reference files of 400 records and a new file of 400 records. `temp_c` is a seasonal wave
  with noise, `pressure_kpa` is N(100, 1) and `flow_lpm` is N(5, 1).
- **Variants.** One seeded column per group and variant. `s` is the column's reference sd and `t` a seeded record in
  150–250, so both parts can have 150 values.

  | Variant | Change | Expected |
  |---|---|---|
  | `offset_late` | + 1.5 s from record t + 1 on | `from_split` |
  | `unit_late` | × 10 from record t + 1 on | `from_split` |
  | `noise_late` | noise added so the sd is 3 s, from record t + 1 on | `from_split` |
  | `offset_early` | + 1.5 s on records 1 to t only | `until_split` |
  | `offset_all` | + 1.5 s on every record | `no_change_point` |
  | `offset_step` | + 1.5 s on every record, and 1.5 s more from record t + 1 | `throughout` |
  | `clean` | nothing | no finding |

- **Scored files.** Files where the changed column has a distribution shift finding.
- **Metrics.** *Expected outcome*. *Split placed*: the split is within 10 records of t + 1. *Items on other columns*:
  notes on a column that was not changed. The tolerance was fixed before the measurement.

## Results

Groups 600–639 (groups 700–739 in brackets):

| Variant | Scored | Expected outcome | Split placed |
|---|---|---|---|
| offset_late | 40 (40) | 39/40 (40/40) | 39/39 (40/40) |
| unit_late | 40 (40) | 40/40 (40/40) | 40/40 (40/40) |
| noise_late | 23 (29) | 23/23 (29/29) | 23/23 (29/29) |
| offset_early | 40 (40) | 40/40 (40/40) | 40/40 (40/40) |
| offset_all | 40 (40) | 40/40 (40/40) | no split |
| offset_step | 40 (40) | 40/40 (40/40) | 40/40 (40/40) |
| clean | 0 (0) | no finding | |
| **all** | **223 (229)** | **222/223 = 99.6% [97.5–99.9] (229/229 = 100% [98.4–100])** | **222/222 (229/229)** |

Notes on columns that were not changed: 0 in both sets. No clean file had a distribution shift to explain.

## What it shows

- **It tells a late fault from a whole-file one.** Faults that start inside the file got "without these records the
  check would pass", with the split within 10 records of the true start. Faults present from the first record got "no
  clear change point". A whole-file fault with a later step got "the whole file differs".
- **The one miss** is group 638. The fault starts at record 154 and the split was placed at record 150, within the
  tolerance. That leaves 149 values before it, one fewer than the rule needs, so the card says the part is too short.
  That is the rule's minimum at work, not a wrong answer.
- **A noise increase is often not a distribution shift at all.** In 11 and 17 of the 40 files the check did not flag
  it, so there was nothing to explain. The single-sensor probes find it there.

## Limits

- Generated data, clean steps and faults written by the authors. On real data a slow drift or a change of the process
  gives a change point too; the note then says where the shift comes from, not that it is a fault.
- One split per sensor: the strongest change point. A file with two separate changes on one sensor is described by its
  strongest one only.
- Both parts need 150 values, so a change in the first or last 150 records of a 400-record file is too short to check.
- The note is computed with the change points, so it is shown in a live analysis and not in a reopened saved one, like
  the change point lines.
