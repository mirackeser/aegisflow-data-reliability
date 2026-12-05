# Results in one page (for the thesis)

**In three sentences.**
1. The core of AegisFlow is rule-based: fixed checks compare a new sensor file with a reference and with itself, and
   fixed probes test which candidate explanations the measurements support.
2. Artificial intelligence only advises: a local model (`qwen3:4b`) adds a suggestion that the Judge checks, and the
   result is the same without it (see the [demo](../demo.md), section "Model kapalıyken").
3. Precision on real data is unknown: real data has no fault labels, so only planted faults were measured, and the
   share of warnings that are real faults cannot be computed.

This page uses only measured numbers. Sections 1–3 were re-measured on 2026-12-04 with the current code, and again on
2026-12-05 after the distribution-shift rule in section 2; no number in sections 1–3 changed. Each section names the
report or tool that produced its numbers, and every result can be re-run. Numbers in square brackets are 95 % Wilson
intervals.

## 1. Synthetic data: false alarms

| Measurement | Result | Source |
| --- | --- | --- |
| 30 generated healthy file pairs, normal (default) | 0 / 30 with any finding | page logic (`sensor.js`) through the workbench API |
| Same, sensitive | 2 / 30 with any finding; 0 / 30 with a problem (both were changes to review) | same |
| Same, loose | 0 / 30 | same |
| Spike checks on clean generated series, all splits | 1 false flag in 54,000 values (0.0019 % [0–0.01]) | [profiling.md](profiling.md) (the test suite checks it against the code) |
| Reference comparison, held-out clean variants | 0 / 36 cases with an unexpected finding (4 variants × 9 groups) | [baseline.md](baseline.md) (same) |

## 2. Faults planted in real data: how many were found

Data: UCI Air Quality, one year of hourly readings from a road-side multisensor device. The faults were planted into the
real data, so their place is known. There are 26 pairs of consecutive two-week windows; in 20 of them a column was fit
to plant on. Tool: [`tools/real_data_fault_trial.cjs`](../../tools/real_data_fault_trial.cjs). The method is in the
[trial](real-data-uci-air-quality.md).

| Fault (20 planted each) | Found, normal | Of these, under "Problems" |
| --- | --- | --- |
| Spike (+10 standard deviations, 3 values) | 16 | 16 |
| Stuck sensor (24 h) | 18 | 17 |
| Calibration offset (+2 standard deviations, half the window) | 13 | 4 |
| Unit error (×10, half the window) | 18 | 17 |
| Dropout (48 h empty) | 19 | 19 |
| Duplicate rows (5) | 20 | 20 |
| **All** | **104 / 120** | **93** |

- **Other sensitivities.** Sensitive found 106 / 120 (94 under "Problems") and loose 108 / 120 (95).
- **Counting rule.** A fault is found only when a new check appears on the planted column, compared with the same
  window unmodified. These counts are therefore a lower bound.
- **Where the rest appear.** The other 11 found faults are under the folded "Changes to review".

**Rule for spikes and level shifts.**
- A spike or level shift whose largest jump exceeds the reference column's whole observed range (max − min) is a
  problem.
- On unmodified pairs the ratio was at most 0.94 for spikes and 0.96 for level shifts, except one level shift at 1.55.
- Planted spikes found were at least 1.12, and the jumps of planted unit errors at least 2.97.
- The threshold is therefore 1. Before this rule, 4 of the 16 spikes and 4 of the 18 unit errors found were under
  "Problems".

**Rule for distribution shifts** (added 2026-12-05).
- A distribution shift whose mean moved more than the reference column's whole observed range is a problem. The size
  is |new mean − reference mean| ÷ (reference max − min), the same threshold of 1 as for spikes.
- On the unmodified pairs the 132 distribution shifts measured at most 0.96. The 12 shifts of planted unit errors
  measured 1.03 to 4.21, and the 11 of planted calibration offsets at most 0.32.
- Before this rule all 12 unit-error shifts were changes to review; now none is. The counts in the table above did not
  change, because each of those unit errors already had a problem card on its column.
- The review's synthetic case (temperature about 20 °C with sd 0.5, flow about 5 with sd 1, 1000 rows) now gives
  problems, not changes: with the two columns swapped, 2 problems; with temperature halved, 1 problem.
- Source: `shift_sizes` in the output of [`tools/real_data_fault_trial.cjs`](../../tools/real_data_fault_trial.cjs);
  the synthetic case is in `apps/local/test_shift_severity_inputs.py` and `apps/local/test_sensor.cjs`.

## 3. Unmodified real data: how much the tool reports

These are the same 26 pairs at normal, before any fault was planted. None came out clean.

| | Median per pair | Largest |
| --- | --- | --- |
| All findings | 14 | 31 |
| Problems | 3 | 16 |
| Changes to review (folded) | 10 | 21 |

- **Effect of the spike rule.** Over the 26 pairs, problems went from 115 to 118 cards. The median stayed 3 and the
  largest went from 14 to 16.
- **Cards by check.** Of the 369 cards:
  - distribution shift 132;
  - spikes 88;
  - level shift 67;
  - empty-rate change 48;
  - empty values 33;
  - role change 1.
- **What the problems are.** Mostly analyser outages, the dataset's `-200` gaps, and distribution shifts with a
  probe-supported mechanism.
- **What the changes are.** Largely differences between fortnights from weather and season.
- **No labels.** Without labels they cannot be split into true and false alarms.

## 4. Limits

- **No natural fault labels.** Detection on real data was measured only on planted faults. Precision on real data
  cannot be computed.
- **One real dataset.** The data comes from one device in one city over one year.
- **Small offsets stay changes.** A calibration offset that no probe supports and that stays within the reference's
  range is a change to review: 9 of the 13 offsets found are there.
- **Slow drifts stay changes.** A synthetic temperature rising slowly by 3 °C over 1000 rows (sd 0.5) gave one change
  to review and no problem: its mean moved less than the reference's range (checked once on the analysis page,
  2026-12-05).
- **The reference matters.** On real data the tool needs a reference from comparable conditions (season, operating
  mode).
  - Against a March reference, November NOx jumps exceed March's whole range and count as problems.
  - A reference that has the same fault hides it. The page names columns where the reference has spikes.
- **Synthetic numbers are about synthetic data.** The generated series and pairs were built by the same authors as the
  checks.
- **Model advice is advisory.** The local model's comment is advisory and checked by the Judge. No root cause, model
  accuracy on real incidents or production use is claimed.
