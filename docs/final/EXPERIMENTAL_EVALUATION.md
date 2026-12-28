# Experimental evaluation

Every number here was measured; the full tables are in `docs/evaluation/segments.md` (synthetic) and
`docs/evaluation/real-data-uci-air-quality.md` (real). Earlier evaluations (fault-size curve, baseline methods,
hypotheses, plant cases) are in `docs/evaluation/`.

## Rules

- **Positive** file: a fault planted in sensor s1. **Negative**: s1 healthy. Every method is scored on s1; its firing on
  the untouched sensor s2 of every file is a separate false-alarm rate.
- **No leakage.** Tuning used only `development`. The code was frozen (SHA-256) before each held-out run. The first
  held-out run (v1) exposed wrong automatic corrections; after the fix, the final numbers come from two new sets that
  had never been run: `held_out_2` and `period_mismatch_2`. The v1 numbers are kept.
- Same files and same rules for every method, including the two baselines `range` and `three_sigma`.

## Synthetic, final unseen set (held_out_2, 576 files: 486 faulty, 90 healthy)

| method | TP | FN | FP | TN | precision | recall | F1 | FPR | false alarm on s2 |
|---|---|---|---|---|---|---|---|---|---|
| range | 392 | 94 | 38 | 52 | 0.912 | 0.807 | 0.856 | 0.422 | 0.708 |
| three_sigma | 361 | 125 | 44 | 46 | 0.891 | 0.743 | 0.810 | 0.489 | 0.000 |
| AegisFlow (before) | 267 | 219 | 0 | 90 | 1.000 | 0.549 | 0.709 | 0.000 | 0.031 |
| change points (A20) | 311 | 175 | 0 | 90 | 1.000 | 0.640 | 0.780 | 0.000 | 0.000 |
| AegisFlow + change points | 381 | 105 | 0 | 90 | 1.000 | 0.784 | 0.879 | 0.000 | 0.031 |

What it means: the baselines find more faults but raise an alarm on 42-49% of healthy files. AegisFlow raises none on
healthy s1, and the change points add 114 faults found (recall 0.549 → 0.784) without a false alarm on healthy files.
Missed by all AegisFlow methods in this set: irregular time stamps (0 of 18; a check for them was added later, `docs/evaluation/small-gaps.md`) and missing values (0 of 18 as a fault in s1's level).
Offsets of 0.5 are found 21 of 54 times; offsets of 2 and 3, 54 of 54.

**Offset location** (216 offsets): 166 located; median start error 0 records, 128 within 2, 154 within 10, largest 43.

**Automatic corrections** (A30 proposal, tried on a copy by A31): 60, all on planted offsets. 0 on healthy files,
0 on drifts (69 drifts sent to a person as `gradual_change`). Value error against the planted size: median 0.041,
largest 0.180 (planted 3.0, estimated 2.82: 0.18 is left). Start error: median 0, largest 1 record. In all 60 copies the
other sensor, the time column and the records before the start are unchanged. The finding is cleared in all 60 trials.
The file's SHA-256, read from disk before and after the chain, is unchanged in all 576 cases.

**Unit changes that start inside the file** (18 cases, ×10 from record 169). With the frozen code they got no proposal:
the unit probe read the whole file, which is not scaled by a power of ten. After the change of 2026-12-24 (the probe
also measures the segment that a clear change point sets apart) the same 18 files were run again: 18 proposals
"divide by 10 from record 169", all 18 findings cleared, the sensor's mean after the correction within 0.150 of the
reference (median 0.026). Healthy files, drifts and offsets got the same proposals as before (0, 0 and 60), and
period_mismatch_2 still gets none. **This is not an unseen-set number:** held_out_2 had been run before the change.
The unseen check is the challenge trial with a new seed (`docs/evaluation/challenge.md`). The real UCI data was
measured again on 2026-12-27; the proposals are the same (below).

## Synthetic, period mismatch (period_mismatch_2, 45 files; new file's cycle 30, references' 24)

AegisFlow: 0 false alarms on 30 healthy files (range 27, three_sigma 5). The change point evidence is "uncertain" on 20
healthy files and nothing is corrected automatically on any file: 10 of the 15 faults are sent to a person
(`change_point_uncertain` 7, `gradual_change` 3). This is the intended safe behaviour; the price is recall: the change
points find only 3 of 15.

## First unseen run, v1 (superseded)

68 automatic corrections: 66 on offsets and **2 on drifts (wrong)**. Largest value error 0.779; largest start error 84
records. On the v1 period-mismatch set one drift was corrected automatically (wrong). This is why A30 now needs flat
sides and quarter agreement.

## Real data (UCI Air Quality, 26 pairs of two-week windows; no fault labels)

- **Unmodified windows** (315 sensor-windows): A20 reports a strong level change in 86 (27%). Without labels we cannot
  say whether these are faults or real changes in the air; we report the rate, not precision.
- **Planted offsets of 2 reference sd at record 169** (312): strong change in 269; start within 2 records in 147,
  within 10 in 181, median error 1, largest 123.
- **Proposed corrections: 34.** Their value is off the planted size by a median 17.9% (largest 91%); 20 of the 34 start
  within 2 records, the worst 57 records off. 132 are sent to a person as gradual, 30 as uncertain (2026-12-27;
  133 and 29 before the probe change of 2026-12-24).
  **This is the rule without the twin.** With the twin asked for the size (2026-12-27, `docs/evaluation/correction-size.md`):
  66 proposals, 57 within 25%, median error 6.4%, largest still 91%. It stays a proposal: a person must
  approve it, and the report of the copy shows the before/after numbers to judge it. The rule was not retuned on this
  data (that would leak the evaluation into the method).

- **After the rule for small gaps** (2026-12-27, `docs/evaluation/small-gaps.md`): 80 of 120 planted faults, 84 with the second
  looks, because more columns are flagged without a planted fault (149 instead of 121). The next item was measured before it.
- **With the sensor twin and the other second looks** (2026-12-27): 94 of 120 planted faults instead of 90, no fault
  hidden, and 118 instead of 121 flagged columns on the 26 unmodified windows. The twin rarely names a sensor here, but
  when a fault makes it name one, it is the faulty one in 10 of 11 cases
  ([real-data-second-looks.md](../evaluation/real-data-second-looks.md)).

## Labelled real data (SKAB, 33 runs of a water loop)

| Method | Fault windows flagged | Healthy windows flagged |
| --- | --- | --- |
| Range | 30/33 | 9/32 |
| Three sigma | 31/33 | 14/32 |
| Isolation Forest | 19/33 | 2/32 |
| LOF | 29/33 | 10/32 |
| AegisFlow, any card | 33/33 | 32/32 |

The healthy process drifts, and AegisFlow asks whether the distribution is the same. It is not, so it shows a card in every
window ([real-data-skab.md](../evaluation/real-data-skab.md)). What the page calls a **problem**, with five other runs as
references and after the change of 2026-12-28 ([moving-process.md](../evaluation/moving-process.md)):

| Method | Fault windows flagged | Healthy windows flagged |
| --- | --- | --- |
| Three sigma | 21/33 | 7/33 |
| AegisFlow, problems, before | 32/33 | 18/33 |
| AegisFlow, problems, now | 25/33 | 8/33 |

On generated files that no rule had seen (groups 2590–2619): files where only the process moved are called a problem in 0 of 30
(18 before), healthy ones in 1 of 30 (6 before), and exactly the faulty sensor is named in 261 of 390 (228 before).

## New in increment 105 (synthetic checks, not a benchmark)

- **Lag between sensors (A21):** `tests/test_sensor_team.py`: lags of 3, 5 and −4 records found exactly; 3 files in
  step and a one-record lag are not reported. Demo pair: the fixed checks pass (13/13), A21 measures 4 records
  (correlation 0.48 at the references' lag, 0.99 at the new lag).
- **Slow drift across files (History):** the four weekly demo files at 0.1 / 0.4 / 0.7 / 1.0 sd are shown as a slow
  drift (+0.4 → +0.7 → +1.0) in `apps/local/test_saved.cjs` and on screen.
