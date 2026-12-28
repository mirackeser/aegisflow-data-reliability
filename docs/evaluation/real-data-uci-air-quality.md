# Trial on real sensor data: UCI Air Quality

The first run of the sensor analysis on data that was not generated for this project. The data is not committed.

## Data

- **Source:** [UCI Machine Learning Repository, dataset 360 "Air Quality"](https://archive.ics.uci.edu/dataset/360/air+quality)
  (De Vito et al.). File: `air+quality.zip`, 1.5 MB, containing `AirQualityUCI.csv`.
- **What it is:** one year (March 2004 to April 2005) of hourly readings from a chemical multisensor device. The device
  stood at road level in an Italian city. It records CO, NMHC, benzene, NOx and NO₂ reference analysers, five metal-oxide
  sensor responses, temperature, relative and absolute humidity.
- **Faults in the data:** missing values are written as `-200`, the format of the original file.
- **Terms:** for research use, no commercial use. This project is a non-commercial capstone. Downloaded with the
  owner's approval, kept only in a temporary folder, and not committed.

## Method

1. Each month became its own CSV with an ISO `ts` column and 13 sensor columns. The original semicolons and decimal
   commas were converted; values were not changed.
2. Reference: 11 March to 9 April 2004 (720 hours). New files: 10 April to 9 May 2004 and November 2004 (720 hours each).
3. Each new file was analysed against the reference through the workbench API with the page's own result logic
   (`sensor.js`). The physical limits were the ones an operator would enter: concentrations ≥ 0, temperature −30…50 °C,
   relative humidity 0…100 %.
4. A second run used copies where `-200` was replaced by an empty cell, as an operator who knows the convention would
   do. This shows what the checks find beyond the missing values.

## What the data contains (counted directly)

| File | `-200` per column |
| --- | --- |
| Reference (Mar–Apr) | CO 68, NMHC 151, NOx 77, NO₂ 77; 27 hours where every column is `-200` |
| April–May | CO 228, NMHC 381, NOx 232, NO₂ 232 |
| November | NMHC 720 (the analyser gave no value all month), CO 41, NOx 62, NO₂ 62 |

## Results

All numbers below are at normal unless stated. They were last measured on 2026-12-05, after the level-shift
persistence rule (a level shift must also move the level, see [profiling.md](profiling.md)); what that rule changed is
under [What the persistence rule changed](#what-the-persistence-rule-changed). "Without the reference rule" is the same
analysis with in-file spikes and level shifts not judged against the reference.

| New file | Without the reference rule | Now: problems · changes to review | What the problems are |
| --- | --- | --- | --- |
| November, `-200` kept | 34 | 8 · 8 | NMHC constant all month (one card with "below the minimum"); a NOx flatline (with values below 0); CO and NO₂ below 0 (41 and 62 records); spikes in NO₂ and NOx and level shifts in CO and NOx larger than March's whole range |
| April, `-200` kept | 29 | 4 · 9 | NMHC and NOx flatlines (with values below 0); CO and NO₂ below 0 (228 and 232 records) |
| April, `-200` blank | 22 | 4 · 4 | empty rate up in CO, NMHC, NO₂ and NOx (the April analyser outages) |
| November, `-200` blank | 32 | 6 · 13 | NMHC empty all month (role and empty-rate change); distribution shifts in RH and S3_NOx with a fault mechanism a probe supports; a NOx spike group and level shift larger than March's whole range |

The changes to review are distribution shifts, spikes and level shifts, each within the reference's range.

The faults the device produced on its own were all found, and all are under "Problems":
- the dead NMHC analyser in November;
- the April outages in CO, NMHC, NOx and NO₂;
- the `-200` gaps, found through the physical limits or the empty-rate check.

All findings (problems + changes) by sensitivity:

| New file | Sensitive | Normal | Loose |
| --- | --- | --- | --- |
| November, `-200` kept | 17 | 16 | 17 |
| April, `-200` kept | 13 | 13 | 12 |
| April, `-200` blank | 6 | 8 | 10 |
| November, `-200` blank | 22 | 19 | 21 |

Loose can report more: the reference then has fewer spikes of its own, so fewer in the new file are left uncounted.

## How spikes and level shifts are judged

Real hourly data has traffic peaks and weather fronts, so a spike is not by itself a fault. Inside the new file, a spike
or level-shift group:

1. **is left uncounted** when the reference has them too:
   - at most twice as often per record (plus 0.2 % of the records);
   - with the largest at most twice the reference's largest;
   - and not larger than the reference's whole range.

   It is still listed under the verdict, with both files' numbers.
2. **is a problem** when its largest jump is larger than the reference column's whole observed range (max − min).
3. **is a change to review** otherwise.

**Why the threshold of rule 2 is 1** (measured at normal on the 26 fortnight pairs below):

| Spike and level-shift groups | Largest jump ÷ reference range |
| --- | --- |
| Unmodified: 89 spike groups | at most 0.94 |
| Unmodified: 70 level-shift groups | at most 1, except one at 1.16 |
| Planted +10 SD spikes found (16) | at least 1.12 |
| Planted ×10 unit errors found, level shifts (15) | at least 2.97 |

A jump larger than everything the reference showed cannot come from the variation the reference showed. Above 1, all
planted spikes and unit-error jumps become problems, against one group on unmodified data.

## How distribution shifts are judged

A distribution shift (a different mean or spread than the reference's) **is a problem** when the column's mean moved
more than the reference column's whole observed range (max − min), and **a change to review** otherwise. The same
threshold of 1 as above, measured at normal on the 26 pairs below (`shift_sizes` in the trial tool's output):

| Distribution shifts | Mean shift ÷ reference range | Changes to review |
| --- | --- | --- |
| Unmodified: 132 | 0.02 to 0.96 | 85 (the other 47 have a probe-supported mechanism) |
| Planted ×10 unit errors: 12 | 1.03 to 4.21 | 0 (before this rule: 12) |
| Planted +2 SD offsets: 11 | 0.10 to 0.32 | 2 |

No month file in the table at the top has a distribution shift above 1 against March.

## Planted faults on real data (measured)

The dataset has no fault labels, so faults were planted into it, and their place is known. The tool is
[`tools/real_data_fault_trial.cjs`](../../tools/real_data_fault_trial.cjs). `-200` is blanked.

**Method.**
- The year is cut into 27 two-week windows. Each window is checked against the one before it (26 pairs), first
  unmodified.
- Then six faults are planted, one at a time, on a sensor column that is at least 90 % filled in both windows. This
  holds in 20 of the 26 pairs:
  - **spike:** three values raised by 10 standard deviations;
  - **stuck:** 24 hours frozen at one value;
  - **offset:** +2 standard deviations from the middle of the window on;
  - **unit:** ×10 from the middle on;
  - **dropout:** 48 hours empty;
  - **duplicate:** five rows repeated.
- A fault counts as **found** when the planted run has a problem card on that column whose check the unmodified run did
  not have there. For duplicates, any new card counts.
- A fault on a column that the unmodified run already flagged with the same check is counted as missed. The numbers are
  therefore a lower bound.

**Found, out of 20 planted** (in brackets: of these, shown under "Problems"):

| Fault | Sensitive | Normal | Loose |
| --- | --- | --- | --- |
| Spike | 16 (15) | 16 (16) | 18 (17) |
| Stuck | 18 (17) | 19 (17) | 19 (17) |
| Offset | 14 (11) | 13 (11) | 13 (11) |
| Unit (×10) | 20 (20) | 19 (17) | 20 (19) |
| Dropout | 16 (16) | 16 (16) | 16 (16) |
| Duplicate rows | 20 (20) | 20 (20) | 20 (20) |
| **All** | **104 (99) / 120** | **103 (97) / 120** | **106 (100) / 120** |

With the spike-size comparison switched off, normal finds 17 of the 20 spikes (16 with it on): a spike larger than the
reference's whole range is never left uncounted.

**Unmodified pairs.** None of the 26 came out clean:

| Sensitivity | All findings, median (largest) | Problems | Changes to review |
| --- | --- | --- | --- |
| Sensitive | 16 (32) | 5 (16) | 9 (22) |
| Normal | 15 (32) | 5 (16) | 9 (22) |
| Loose | 13 (30) | 5 (16) | 8 (21) |

Cards at normal, 404 in all:

| Check | Cards | Pairs with it |
| --- | --- | --- |
| Distribution shift | 132 | 25 |
| Spikes | 89 | 25 |
| Level shift | 70 | 23 |
| Empty-rate change | 79 | 15 |
| Empty values | 33 | 23 |
| Role change | 1 | 1 |

What this shows:
- **Problems:** 162 of the 404 cards over the 26 pairs (131 of 373 before the small-gap rule of 2026-12-27, 117 before
  the 2026-12-22 spread-probe change). These are mostly the analysers' outages (empty values), the
  `-200` gaps, and distribution shifts with a probe-supported mechanism.
- **Changes to review:** largely weather and season, which change from one fortnight to the next.
- **No labels.** Without labels, true and false alarms cannot be told apart.
- **Reference.** On this hourly outdoor data the tool needs a reference from comparable conditions (the same season or
  operating mode) to be useful.

## What the persistence rule changed

On 2026-12-05 the level-shift check gained a persistence condition: the medians of the 5 records before and after a
jump must differ by at least half the jump. Everything above was measured again with it. Compared with the previous
rule:

| Measure | Before | After |
| --- | --- | --- |
| Planted faults found at sensitive / normal / loose (under Problems) | 106 (94) / 104 (93) / 108 (95) | 107 (95) / 106 (93) / 109 (96) |
| Unmodified pairs at normal: problems, median (largest) | 3 (16) | 3 (15) |
| Unmodified pairs at normal: changes to review, median (largest) | 10 (21) | 10 (23) |
| Unmodified cards at normal: all / spikes / level shifts | 369 / 88 / 67 | 373 / 89 / 70 |
| Month files, without the reference rule (November, April, April blank, November blank) | 35, 30, 23, 33 | 34, 29, 22, 32 |

The rule applies to the reference as well. The reference then has fewer level shifts of its own, so a jump in the new
file is left uncounted less often; this is why some card counts went up although the check itself became stricter.

## What the spread-probe change did

On 2026-12-22 the spread-ratio probe started measuring the spread inside the two parts of one clear change point
(diagnosed in [fault-size-curve.md](fault-size-curve.md): an offset over half of the file widened the whole-file
spread, so it read as more noise). Everything in the two tables above was measured again with it. Compared with the
previous probe:

| Measure | Before | After |
| --- | --- | --- |
| Planted faults found at sensitive / normal / loose (under Problems) | 107 (95) / 106 (93) / 109 (96) | 107 (102) / 106 (100) / 109 (103) |
| Planted offsets under Problems, sensitive / normal / loose | 4 / 4 / 4 of 20 | 11 / 11 / 11 of 20 |
| Unmodified pairs at normal: problems, median (largest) | 3 (15) | 5 (15) |
| Unmodified cards at normal that are problems | 117 of 373 | 131 of 373 |
| Unmodified distribution shifts with a probe-supported mechanism | 33 of 132 | 47 of 132 |

What is found did not change, only what counts as a problem. On unmodified data 14 more cards are problems, in 12 of
the 26 pairs (fewer in 3). These data have no labels, so whether those 14 are real faults is not known; the change
was made for planted offsets, after their results were seen.

## Measured again on 2026-12-27

The file was downloaded again and the trial repeated at all three sensitivities. Every number of the planted faults and
the unmodified pairs came out the same. The month files at the top were not measured again. What the sensor twin and the
other second looks add on this data is in [real-data-second-looks.md](real-data-second-looks.md).

## What the small-gap rule changed

The rule that small gaps count ([small-gaps.md](small-gaps.md)) came after that repeat. The trial was run again with it
on 2026-12-28, and the two tables above show this last run:

| Measure | Before | Now |
| --- | --- | --- |
| Planted faults found at sensitive / normal / loose (under Problems) | 107 (102) / 106 (100) / 109 (103) | 104 (99) / 103 (97) / 106 (100) |
| Planted dropouts found, at each sensitivity | 19 of 20 | 16 of 20 |
| Unmodified pairs at normal: all findings, problems, median (largest) | 14 (32), 5 (15) | 15 (32), 5 (16) |
| Unmodified cards at normal: all / problems / empty-rate change | 373 / 131 / 48 | 404 / 162 / 79 |

Only the dropouts changed. Three were planted on columns whose own gaps the rule now reports in the unmodified window
too, and a fault on a column already flagged with the same check counts as missed. Their cards are still shown.

## Limits of this trial

- **A different season can make a jump look severe.** In November, NOx jumps exceed March's whole range and count as
  problems. A reference from the same season would avoid this.
- **The distribution shifts are real differences, not necessarily faults.** Comparing November with spring catches the
  season as well as the sensors. A reference from the same season, or several months as references, would separate
  the two. The page says "possible explanation", never "cause".
- **No natural fault labels beyond `-200`.** Detection was measured on planted faults (above), not on the device's own
  faults. Precision is unknown: the unmodified pairs have no labels, so how many of their warnings are real faults was
  not measured. Marking a sample of them by hand would be the next measurement.
- **The reference decides the result.** The same file gives different cards against a different reference: a
  reference from another season turns weather into distribution shifts and large jumps into problems.
- **One device, one city, one year.** The trial says nothing about other plants or sensor types.

## Reproduce

1. Download and unpack the zip into a folder outside the repository.
2. Cut the months as described above (`Date` + `Time` → `ts`, `;` → `,`, decimal comma → point).
3. On the analysis page, give the March file as the reference and a later month as the new file.
4. Enter the physical limits under "Sensor names".
5. For the planted faults, start the workbench and run `node tools/real_data_fault_trial.cjs <AirQualityUCI.csv> normal`.
