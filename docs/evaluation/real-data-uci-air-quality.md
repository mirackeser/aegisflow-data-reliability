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
| November, `-200` kept | 36 problems | 14 | NMHC dead all month (one card: constant column + below the minimum, 720 records); CO and NO₂ below 0 (41 and 62 records, the `-200` gaps); a NOx flatline; seven distribution shifts; two level shifts and one spike group that are more frequent than in March |
| April, `-200` kept | 32 | 13 | CO and NO₂ below 0 (228 and 232 records); NMHC and NOx flatlines with the same records below 0; six distribution shifts |
| April, `-200` blank | 26 | 8 | empty rate up in CO, NMHC, NO₂ and NOx (the April analyser outages); one distribution shift |
| November, `-200` blank | 33 | 19 | NMHC empty all month (role and empty-rate change); seven distribution shifts; ten spike or shift groups that are more frequent than in March |

All the planted-by-nature faults were found:
- the dead NMHC analyser in November;
- the April outages in CO, NMHC, NOx and NO₂;
- the `-200` gaps, through the physical limits or the empty-rate check.

Sensitivity changed little after the change below: November gave 14 problems at sensitive and normal and 13 at loose.
April gave 13, 13 and 12. These counts were taken with the earlier sensitive threshold of 3.5; it is now 4.25.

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

## Limits of this trial

- **The distribution shifts are real differences, not necessarily faults.** Comparing November with spring catches the
  season as well as the sensors. A reference from the same season, or several months as references, would separate
  the two. The page says "possible explanation", never "cause".
- **No labelled faults beyond `-200`.** The dataset has no fault labels except the `-200` gaps, so precision and
  recall cannot be computed from it. The counts above are what the analysis reported, read by hand.
- **One device, one city, one year.** The trial says nothing about other plants or sensor types.

## Reproduce

1. Download and unpack the zip into a folder outside the repository.
2. Cut the months as described above (`Date` + `Time` → `ts`, `;` → `,`, decimal comma → point).
3. On the analysis page, give the March file as the reference and a later month as the new file.
4. Enter the physical limits under "Sensor names".
