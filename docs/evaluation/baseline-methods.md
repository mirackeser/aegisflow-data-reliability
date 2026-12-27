# AegisFlow against two simple methods on real data

Simple methods are strong baselines in time-series anomaly detection (Sarfraz et al., ICML 2024). This report runs two
of them on the same planted faults and unmodified pairs as the [real-data trial](real-data-uci-air-quality.md), with
one counting rule for all methods.

Measured on 2026-12-13 at normal sensitivity, and again on 2026-12-22 after the spread-probe change (the tables show
the new numbers; the change is described in [fault-size-curve.md](fault-size-curve.md)). Repeated on 2026-12-27 with the
same numbers; with the sensor twin and the other second looks: [real-data-second-looks.md](real-data-second-looks.md). Tool: [`tools/baseline_methods.cjs`](../../tools/baseline_methods.cjs).

## Methods

Each method names the columns it flags in a new two-week window, judged against the window before it (the reference).

| Method | Flags a column when |
| --- | --- |
| Range | any value lies outside the reference column's observed minimum and maximum |
| Three sigma | any value lies outside the reference column's mean ± 3 standard deviations |
| AegisFlow, any card | the analysis page shows any card on the column (problems and changes to review) |
| AegisFlow, problems | the analysis page shows a problem card on the column |

The two simple methods were not tuned; their only parameter is the rule itself.

## Counting rule

- **Found.** A planted fault is found when the method flags the planted column and did not flag it in the same window
  unmodified. For duplicate rows, any newly flagged column counts.
- **Same plantings as the trial.** The tool replays the trial's seed and order, so every method sees the same 120 faults
  in the same places.
- **Stricter than the trial's rule.** This rule works per column. The trial also counts a new *check* on a column that
  already had another one, and finds 106 of 120 with the same plantings (re-checked by the tool). Here AegisFlow's
  any-card count is lower for that reason.
- **Load on healthy data.** On the 26 unmodified pairs, how many of the 13 columns each method flags.

## Results (normal)

**Planted faults found (20 of each kind)**

| Fault | Range | Three sigma | AegisFlow, any card | AegisFlow, problems |
| --- | --- | --- | --- | --- |
| Spike (+10 sd) | 2 | 10 | 5 | 17 |
| Stuck sensor (24 h) | 0 | 0 | 7 | 12 |
| Calibration offset (+2 sd) | 2 | 9 | 9 | 9 |
| Unit error (× 10) | 6 | 10 | 7 | 15 |
| Dropout (48 h empty) | 0 | 0 | 10 | 17 |
| Duplicate rows (5) | 0 | 0 | 20 | 20 |
| **All (of 120)** | **10 (8 %) [5–15]** | **29 (24 %) [17–33]** | **58 (48 %) [40–57]** | **90 (75 %) [67–82]** |

**Columns flagged on the 26 unmodified pairs (of 13)**

| Method | Median per pair | Largest | Pairs with none | Column flags in all |
| --- | --- | --- | --- | --- |
| Range | 10 | 12 | 0 | 242 |
| Three sigma | 7 | 11 | 0 | 177 |
| AegisFlow, any card | 10 | 13 | 0 | 256 |
| AegisFlow, problems | 5 | 13 | 0 | 121 |

> **On 2026-12-27** a rule for small gaps was added ([small-gaps.md](small-gaps.md)). It flags more columns of this data
> even without a planted fault, so the counts above changed: AegisFlow under "Problems" 90 to 80 of 120, with 149 instead of 121 columns flagged on unmodified pairs; range and three sigma are the same. The tables above show the measurement as it was made.

## What it shows

- **The simple methods flag most columns on healthy real data.** Two weeks of hourly air-quality data rarely stay within
  the previous two weeks' range: the range method flags a median of 10 of 13 columns on unmodified pairs, three sigma 7.
  A fault on an already flagged column adds nothing, so they find few planted faults (10 and 29 of 120).
- **AegisFlow's problem group separates better.** It flags a median of 5 columns on unmodified pairs and finds 90 of 120
  planted faults with the same per-column rule. With its changes to review included it flags a median of 10 columns,
  like the range method; that is why the changes are folded.
- **Structural faults need structural checks.** Stuck values, empty stretches and duplicate rows stay inside the
  reference's range; the value methods find none of them, AegisFlow finds 12, 17 and 20.
- **Calibration offsets after the change.** Before 2026-12-22, three sigma found 9 of 20 offsets and AegisFlow's
  problem group 3, because an offset over half a window was read as more noise. With the spread measured on each side
  of a clear change point, the problem group finds 9, like three sigma.
- **The cost of the change.** The problem group now flags more columns on unmodified pairs (median 5 instead of 3, 121
  column flags instead of 111). A fault on a column that is already flagged counts as missed, so spikes (19 to 17),
  stuck values (14 to 12) and unit errors (17 to 15) lost two each; the total stays 90 of 120.

## Limits

- The load on healthy data is not precision: without natural fault labels it is unknown how many of these flags are
  real faults. The comparison shows how much each method flags, not how often it is right.
- One dataset, one sensitivity, 20 plantings per kind; the simple methods were not tuned (a wider band would flag less
  and find less).
- The faults are planted, by the same authors who wrote the checks.
