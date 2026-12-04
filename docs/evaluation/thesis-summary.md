# Results in one page (for the thesis)

This page uses only measured numbers. Each section names the report or tool that produced them, and every result can be
re-run. Numbers in square brackets are 95 % Wilson intervals.

## 1. Synthetic data: false alarms

| Measurement | Result | Source |
| --- | --- | --- |
| Whole analyses on 30 generated healthy file pairs, sensitive | 2 / 30 with any finding; 0 / 30 with a definite problem (both were spikes, shown as changes to review) | page logic (`sensor.js`) through the workbench API, measured 2026-12-04 |
| Same, normal (default) | 0 / 30 | same |
| Same, loose | 0 / 30 | same |
| Spike checks on clean generated series, all splits | 1 false flag in 54,000 values (0.0019 % [0–0.01]) | [profiling.md](profiling.md) |
| Reference comparison, held-out clean variants | 0 / 36 cases with an unexpected finding (4 variants × 9 groups) | [baseline.md](baseline.md) |

## 2. Faults planted in real data: how many were found

Data: UCI Air Quality, one year of hourly readings from a road-side multisensor device. The faults were planted into
the real data, so their place is known. There are 26 pairs of consecutive two-week windows; in 20 of them a column was
fit to plant on. Tool: [`tools/real_data_fault_trial.cjs`](../../tools/real_data_fault_trial.cjs). The method is in the
[trial](real-data-uci-air-quality.md).

| Fault (20 planted each) | Found, normal | Of these, shown under "Problems" |
| --- | --- | --- |
| Spike (+10 standard deviations, 3 values) | 16 | 4 |
| Stuck sensor (24 h) | 18 | 17 |
| Calibration offset (+2 standard deviations, half the window) | 13 | 4 |
| Unit error (×10, half the window) | 18 | 4 |
| Dropout (48 h empty) | 19 | 19 |
| Duplicate rows (5) | 20 | 20 |
| **All** | **104 / 120** | **68** |

- **Other sensitivities.** Sensitive found 106 / 120 and loose 108 / 120.
- **Counting rule.** A fault is found only when a new check appears on the planted column, compared with the same
  window unmodified. These counts are therefore a lower bound.
- **Where the rest appear.** The other 36 found faults appear under the folded "Changes to review".

## 3. Unmodified real data: how much the tool reports

These are the same 26 pairs at normal, before any fault was planted. None came out clean.

| | Median per pair | Largest |
| --- | --- | --- |
| All findings | 14 | 31 |
| Problems (definite) | 3 | 14 |
| Changes to review (folded) | 10 | 21 |

Of the 368 problem cards on these pairs:

| Check | Cards | Pairs with the check | Group on the page |
| --- | --- | --- | --- |
| Distribution shift | 132 | 25 | changes to review |
| Isolated jump (spike) | 88 | 25 | changes to review |
| Level shift | 66 | 24 | changes to review |
| Empty-rate change | 48 | 12 | problems |
| Empty values | 33 | 23 | problems |
| Role change | 1 | 1 | problems |

The problems here are mostly real: the dataset marks analyser outages as `-200`, which the trial blanked. The changes
are differences between fortnights, which on outdoor hourly data come largely from weather and season. Without labels,
they cannot be split into true and false alarms.

## 4. Limits

- **No natural fault labels.** Detection on real data was measured only on planted faults. Precision on real data
  cannot be computed.
- **One real dataset.** The data comes from one device in one city over one year.
- **Statistical faults are not separated from change.** A unit error or calibration offset that the fixed probes do
  not support is shown as a change to review, not as a problem: 14 of the 18 unit errors found landed there.
- **The reference matters.** On real data the tool needs a reference from comparable conditions (season, operating
  mode). A reference that has the same fault hides it; the page names columns where the reference has spikes.
- **Synthetic numbers are about synthetic data.** The generated series and pairs were built by the same authors as the
  checks.
- **Model advice is advisory.** The local model's comment is advisory and checked by the Judge. No root cause, model
  accuracy on real incidents or production use is claimed.
