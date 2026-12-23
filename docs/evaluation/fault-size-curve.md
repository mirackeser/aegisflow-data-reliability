# Fault-size curve on real data

How large a planted fault must be before the sensor analysis finds it. It answers a known critique of evaluations with
planted faults: very large faults are found by almost any method (Wu and Keogh, 2022), so one size says little.

Measured on 2026-12-13 at normal sensitivity, on main `ad40841`, and again on 2026-12-22 after the spread-probe change
(see [the section below](#after-the-spread-probe-change-2026-12-22)). Tool:
[`tools/fault_size_curve.cjs`](../../tools/fault_size_curve.cjs).

## Method

- **Data.** The same data, windows and analysis as the [real-data trial](real-data-uci-air-quality.md): UCI Air Quality,
  each two-week window (336 hourly records) checked against the one before. 20 of the 26 pairs have a column fit to
  plant on (at least 90 % filled in both windows).
- **Sizes.**
  - Spikes: three values raised by 3, 5, 7 or 10 standard deviations of the column in the new window.
  - Calibration offset: the second half of the window raised by 0.5, 1, 2 or 3 standard deviations.
  - Unit error: the second half of the window multiplied by 1.5, 2, 5 or 10.
- **Same place at every size.** For each pair and fault kind the column and the places are fixed by a seed, so the
  points of one curve differ only in size. The seeds differ from the trial's, so the trial's size (10, 2 and 10) is a
  second sample of the same setting, not a copy of it.
- **Counting rule.** The trial's rule: a fault is found when a new check appears on the planted column compared with
  the same window unmodified. "Under Problems" means that new check is a problem card, not only a change to review.
  Rates are found / planted with a 95 % Wilson interval.

## Results (normal, before the change)

| Fault | Size | Found | Under "Problems" |
| --- | --- | --- | --- |
| Spike | 3 sd | 13 / 20 (65 %) [43–82] | 2 / 20 (10 %) [3–30] |
| Spike | 5 sd | 14 / 20 (70 %) [48–85] | 9 / 20 (45 %) [26–66] |
| Spike | 7 sd | 16 / 20 (80 %) [58–92] | 15 / 20 (75 %) [53–89] |
| Spike | 10 sd | 16 / 20 (80 %) [58–92] | 16 / 20 (80 %) [58–92] |
| Calibration offset | 0.5 sd | 5 / 20 (25 %) [11–47] | 2 / 20 (10 %) [3–30] |
| Calibration offset | 1 sd | 8 / 20 (40 %) [22–61] | 2 / 20 (10 %) [3–30] |
| Calibration offset | 2 sd | 14 / 20 (70 %) [48–85] | 5 / 20 (25 %) [11–47] |
| Calibration offset | 3 sd | 15 / 20 (75 %) [53–89] | 0 / 20 (0 %) [0–16] |
| Unit error | × 1.5 | 14 / 20 (70 %) [48–85] | 4 / 20 (20 %) [8–42] |
| Unit error | × 2 | 19 / 20 (95 %) [76–99] | 10 / 20 (50 %) [30–70] |
| Unit error | × 5 | 20 / 20 (100 %) [84–100] | 20 / 20 (100 %) [84–100] |
| Unit error | × 10 | 20 / 20 (100 %) [84–100] | 20 / 20 (100 %) [84–100] |

## What it shows

- **Spikes.** Most spikes of 7 standard deviations or more are found and counted as problems; at 3 standard deviations
  two thirds are found but almost all only as changes to review. The spike check's threshold (4.5 robust standard
  deviations of the second difference) is the reason small spikes in noisy real data are missed.
- **Unit errors.** A factor of 5 or more is always found and always a problem. A factor of 1.5, like a wrong gain, is
  found in 14 of 20 cases but is a problem in only 4.
- **Calibration offsets are the weak case.** Even at 3 standard deviations a quarter are missed, and the share under
  "Problems" did not grow with the size: 5 of 20 at 2 sd, 0 of 20 at 3 sd (before the 2026-12-22 change).

## Why a larger offset is less often a problem

Checked on the five pairs where the 2 sd offset was a problem and the 3 sd offset was not (2026-12-13, same tool and
seeds):

- In all five, the planted column's distribution shift was a problem at 2 sd because a probe supported a mechanism
  other than a genuine change (calibration offset in four, noise increase in one). At 3 sd no probe supported a
  mechanism, so the same card became a change to review.
- The spread-ratio probe compares the standard deviation of the **whole** new file with the reference's. An offset over
  half of the file adds to that spread: with an offset of d standard deviations over half the records the spread grows
  by about √(1 + d²/4), that is 1.41 at 2 sd and 1.80 at 3 sd (calculated, for a column whose own spread does not
  change). The probe supports a calibration offset only when the spread ratio is between 0.8 and 1.25 and refutes it
  above 1.5, so a larger partial offset reads as more noise, not as an offset.
- In other words the probe assumes that an offset covers the whole file. An offset that starts inside the file needs
  its change point first, and the two parts compared apart. This is the case for change-point methods such as CUSUM
  (Page, 1954) or PELT (Killick et al., 2012). The fix below reuses the single change point the project already had.

## After the spread-probe change (2026-12-22)

The spread-ratio probe now asks the existing single change-point estimate (`changepoint.change_point`, its own fixed
`clear` threshold) first. When it finds one clear split, the spread is the pooled standard deviation inside the two
parts, and the mean shift is that of the part farther from the reference. Without a clear split nothing changes. No
probe threshold changed. Same tool, data, seeds and counting rule, on branch `fix/kalibrasyon-kaymasi` (2026-12-22):

| Fault | Size | Found | Under "Problems" |
| --- | --- | --- | --- |
| Spike | 3 sd | 13 / 20 (65 %) [43–82] | 2 / 20 (10 %) [3–30] |
| Spike | 5 sd | 14 / 20 (70 %) [48–85] | 9 / 20 (45 %) [26–66] |
| Spike | 7 sd | 16 / 20 (80 %) [58–92] | 15 / 20 (75 %) [53–89] |
| Spike | 10 sd | 16 / 20 (80 %) [58–92] | 16 / 20 (80 %) [58–92] |
| Calibration offset | 0.5 sd | 5 / 20 (25 %) [11–47] | 4 / 20 (20 %) [8–42] |
| Calibration offset | 1 sd | 8 / 20 (40 %) [22–61] | 6 / 20 (30 %) [15–52] |
| Calibration offset | 2 sd | 14 / 20 (70 %) [48–85] | 9 / 20 (45 %) [26–66] |
| Calibration offset | 3 sd | 15 / 20 (75 %) [53–89] | 10 / 20 (50 %) [30–70] |
| Unit error | × 1.5 | 14 / 20 (70 %) [48–85] | 7 / 20 (35 %) [18–57] |
| Unit error | × 2 | 19 / 20 (95 %) [76–99] | 10 / 20 (50 %) [30–70] |
| Unit error | × 5 | 20 / 20 (100 %) [84–100] | 20 / 20 (100 %) [84–100] |
| Unit error | × 10 | 20 / 20 (100 %) [84–100] | 20 / 20 (100 %) [84–100] |

- **Offsets.** What is found does not change (the change is in classification, not detection). The share under
  "Problems" now grows with the size: 4, 6, 9 and 10 of 20 instead of 2, 2, 5 and 0. A quarter of the 3 sd offsets are
  still not found, and half of them are still only changes to review.
- **Unit error × 1.5** (a wrong gain) is a problem in 7 of 20 instead of 4. Spikes are unchanged.
- **The cost.** On the 26 unmodified pairs, more cards are problems: 131 of 373 instead of 117 (median per pair 5
  instead of 3; [real-data trial](real-data-uci-air-quality.md)). Real data has no labels, so whether these are real
  faults is unknown.
- The change was made after these results were seen. It is a measured fix of one diagnosed cause, not an independent
  test.

## Limits

- One dataset, one sensitivity (normal), 20 plantings per point: the intervals are wide.
- Sizes are relative to the column's spread in the new window, which includes daily cycles; "3 sd" is therefore a
  large change in absolute terms for some columns and a small one for others.
- Synthetic faults in real data, not natural ones. Precision is still not measured.
