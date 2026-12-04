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

| New file | Before the change below | After | What the problems are |
| --- | --- | --- | --- |
| November, `-200` kept | 36 problems | 16 | NMHC dead all month (one card: constant column + below the minimum, 720 records); CO and NO₂ below 0 (41 and 62 records, the `-200` gaps); a NOx flatline; seven distribution shifts; two level shifts and one spike group that are more frequent than in March |
| April, `-200` kept | 32 | 13 | CO and NO₂ below 0 (228 and 232 records); NMHC and NOx flatlines with the same records below 0; six distribution shifts |
| April, `-200` blank | 26 | 8 | empty rate up in CO, NMHC, NO₂ and NOx (the April analyser outages); one distribution shift |
| November, `-200` blank | 33 | 20 | NMHC empty all month (role and empty-rate change); seven distribution shifts; ten spike or shift groups that are more frequent than in March |

All the planted-by-nature faults were found:
- the dead NMHC analyser in November;
- the April outages in CO, NMHC, NOx and NO₂;
- the `-200` gaps, through the physical limits or the empty-rate check.

Sensitivity changed little after the change below: November gave 14 problems at sensitive and normal and 13 at loose.
April gave 13, 13 and 12. These counts were taken with the earlier sensitive threshold of 3.5 (now 4.25) and before
spike size was compared (the "After" column includes it).

## What the trial changed

Before this trial, real hourly data produced about twenty "spike" and "level shift" groups per month. The reference
month had about as many:
- the morning and evening traffic peaks;
- weather fronts.

They were counted as problems, which buried the real faults.

Spikes and level shifts inside the new file are now judged against the reference. A column counts only if the new file
has them more than twice as often per record as the reference, plus 0.2 % of the records. The rest are listed once
under the verdict as "not counted, because the reference has them about as often", so nothing is hidden. On the
synthetic examples nothing changes, because their reference has no spikes.

Spike size is compared as well (fifth review). With the frequency rule alone, a file with eight spikes of 500 on a flow
of about 5 passed as consistent when the reference had four small spikes. A spike group is now left uncounted only when
the new file's largest spike is at most twice the reference's largest in that column, as well as no more frequent. On
this data that added two problems in November and none in April.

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

**Found, out of 20 planted:**

| Fault | Sensitive | Normal | Loose |
| --- | --- | --- | --- |
| Spike | 15 | 16 | 17 |
| Stuck | 18 | 18 | 19 |
| Offset | 14 | 13 | 13 |
| Unit (×10) | 20 | 18 | 20 |
| Dropout | 19 | 19 | 19 |
| Duplicate rows | 20 | 20 | 20 |
| **All** | **106 / 120** | **104 / 120** | **108 / 120** |

Without the spike-size comparison, normal found 10 of the 20 spikes.

**Problems reported on unmodified pairs.** None of the 26 unmodified pairs came out clean:

| Sensitivity | Median problems | Largest |
| --- | --- | --- |
| Sensitive | 14 | 31 |
| Normal | 14 | 31 |
| Loose | 12 | 30 |

Pairs with each check, at normal: distribution shift 25, spikes 25, level shifts 24, empty values 23, empty-rate change
12, role change 1.

Of the 368 cards, 286 are distribution shifts (132), spikes (88) and level shifts (66). The result page now shows these as
"changes to review", folded and counted apart from the definite problems:
- per pair, a median of 3 problems (largest 14) and 10 changes (largest 21);
- the title gives both numbers, and nothing is dropped.

Detection did not change, because no threshold changed: 104 / 120 at normal. Of the 104 faults found, 68 show under
"Problems". The rest are under "Changes to review". Most unit errors (14 of 18) and offsets (9 of 13) are among them,
unless a fixed probe supports the mechanism. The [one-page summary](thesis-summary.md) has the tables. Part of this is real: the analysers' outages, the `-200` gaps and weather that changes from one
fortnight to the next. Without labels it cannot be split into true and false alarms. On this hourly outdoor data the
tool reports differences in almost every fortnight. It needs a reference from comparable conditions, such as the same
season or the same operating mode, to be useful. Loose finds slightly more planted spikes because fewer spikes are
already flagged in the unmodified runs, so fewer planted ones are masked.

## Limits of this trial

- **The distribution shifts are real differences, not necessarily faults.** Comparing November with spring catches the
  season as well as the sensors. A reference from the same season, or several months as references, would separate
  the two. The page says "possible explanation", never "cause".
- **No natural fault labels beyond `-200`.** Detection was measured on planted faults (above), not on the device's own
  faults. Precision cannot be computed, because the unmodified pairs have no labels.
- **One device, one city, one year.** The trial says nothing about other plants or sensor types.

## Reproduce

1. Download and unpack the zip into a folder outside the repository.
2. Cut the months as described above (`Date` + `Time` → `ts`, `;` → `,`, decimal comma → point).
3. On the analysis page, give the March file as the reference and a later month as the new file.
4. Enter the physical limits under "Sensor names".
5. For the planted faults, start the workbench and run `node tools/real_data_fault_trial.cjs <AirQualityUCI.csv> normal`.
