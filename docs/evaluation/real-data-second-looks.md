# The sensor twin and the other second looks on real data

The [real-data trial](real-data-uci-air-quality.md) of 2026-12-22 used only the fixed checks. Since then the analysis
page also asks whether the sensors moved together ([sensor-twin.md](sensor-twin.md)), whether a sensor keeps the usual
level of its hour or weekday ([context-profiles.md](context-profiles.md)) and whether the references differ as much
among themselves ([reference-variation.md](reference-variation.md)). This report measures them on the same real data.

Measured on 2026-12-27 at normal sensitivity. Data: UCI Air Quality, downloaded again from
[the official page](https://archive.ics.uci.edu/dataset/360/air+quality) with the owner's approval, not committed
(`air+quality.zip`, SHA-256 `d4a64013fb385288a8a48d9d193ca7079b2e1bbddf6f8d458feb8c08ab2b8a2a`). Tool:
[`tools/real_data_second_looks.cjs`](../../tools/real_data_second_looks.cjs).

> **Later the same day** a rule for small gaps was added ([small-gaps.md](small-gaps.md)). It flags more columns of this data
> even without a planted fault, so the counts below changed: 94 to 84 of 120 with one reference, 60 to 55 of 66 with three. The tables show the measurement as it was made.

## The old numbers first

The trial, the method comparison and the correction measurement were run again with their own tools. Planted faults
found (107, 106 and 109 of 120 at sensitive, normal and loose), the cards on unmodified pairs (373, of these 131
problems) and the per-column comparison (10, 29, 58 and 90 of 120) are the same as on 2026-12-22. The work done since
then did not change what the fixed checks find on real data.

## Method

- **Windows, faults, counting rule:** those of [baseline-methods.md](baseline-methods.md). A fault is found when the
  planted column is flagged and was not flagged in the same window unmodified.
- **Two set-ups,** fixed before any result was seen:
  - *one reference:* each two-week window against the one before, as published (26 windows, 120 faults);
  - *three references:* against the three windows before, as three files. The references' own variation needs at least
    three. A fault is planted only on a column at least 90% filled in all four windows (24 windows, 66 faults).
- **Second looks:** the problem cards, without the columns for which the page says that they moved together, keep their
  usual level or vary as much between the references, plus the one sensor the twin singles out. The page removes no
  card; it adds a sentence. This row counts what a person who follows the sentences is left with.
- **Named:** only the one sensor that the twin singles out.

The two set-ups have different windows and faults, so their rows are not compared with each other.

## Results

**One reference: planted faults found (20 of each kind)**

| Method | Spike | Stuck | Offset | Unit | Dropout | Duplicate | All |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Range | 2 | 0 | 2 | 6 | 0 | 0 | 10/120 (5–15%) |
| Three sigma | 10 | 0 | 9 | 10 | 0 | 0 | 29/120 (17–33%) |
| AegisFlow, problems | 17 | 12 | 9 | 15 | 17 | 20 | 90/120 (67–82%) |
| AegisFlow, with the second looks | 17 | 13 | 10 | 16 | 18 | 20 | 94/120 (70–85%) |
| Named by the twin | 4 | 1 | 2 | 3 | 0 | 0 | 10/120 (5–15%) |

**Three references: planted faults found (11 of each kind)**

| Method | Spike | Stuck | Offset | Unit | Dropout | Duplicate | All |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Range | 5 | 0 | 3 | 7 | 0 | 0 | 15/66 (14–34%) |
| Three sigma | 6 | 0 | 5 | 8 | 0 | 0 | 19/66 (19–41%) |
| AegisFlow, problems | 11 | 8 | 6 | 8 | 9 | 11 | 53/66 (69–88%) |
| AegisFlow, with the second looks | 11 | 9 | 9 | 10 | 10 | 11 | 60/66 (82–96%) |
| Named by the twin | 6 | 0 | 4 | 3 | 0 | 0 | 13/66 (12–31%) |

**Columns flagged on unmodified windows (of 13)**

| Method | One reference: median, largest, all | Three references: median, largest, all |
| --- | --- | --- |
| Range | 10, 12, 242 | 6, 12, 149 |
| Three sigma | 7, 11, 177 | 7, 10, 150 |
| AegisFlow, problems | 5, 13, 121 | 3, 13, 90 |
| AegisFlow, with the second looks | 4, 13, 118 | 2, 13, 79 |

**What the sentences speak for on unmodified windows** (problem columns; one column can have more than one reason)

| Reason | One reference | Three references |
| --- | --- | --- |
| Moved together with the others | 4 columns in 3 windows | 5 columns in 5 windows |
| Keeps the usual level of its hour or weekday | 2 columns in 2 windows | 8 columns in 7 windows |
| Varies as much between the references | not possible | 10 columns in 8 windows |

## What it shows

- **No planted fault was hidden.** Every fault the problem cards found is still found with the second looks, in both
  set-ups. The 4 and 7 extra faults are on columns that the second looks freed from a flag or that the twin named.
- **The relief on healthy data is small.** With one reference the flags fall from 121 to 118, with three from 90 to 79.
  Not one unmodified window becomes clean. The gain measured on generated files (10 to 5 of 60 clean files flagged) does
  not carry over: outages and empty values make many of these cards, and no sentence speaks for them. The next step came
  from this: sensors that go silent together are now shown as one event ([shared-outages.md](shared-outages.md)).
- **The twin names few sensors on real data, and mostly the right one.** It names the faulty sensor in 10 of 100 faults
  on one sensor (6–17%) and in 14 of 55 (16–38%). When the fault made it name a new sensor, that was the faulty one in
  10 of 11 and 13 of 13 cases. On unmodified windows it names a sensor in 3 of 26 and 4 of 24. Without labels it is
  unknown whether these are faults.
- **More references help the second looks.** Two of them were hardly used with one reference. Give the analysis at
  least three reference files.

## Proposed corrections

`tools/real_data_segments.py` now also asks the twin (one reference, 312 planted offsets of 2 reference standard
deviations). The 34 proposals and their errors are as before: median 17.9%, largest 91%, 21 within 25% of the planted
size. The twin held back none of them. On the unmodified windows 3 corrections are proposed; for 1 of them the sensor
still agrees with the others, so it now goes to a person instead.

Later the same day the twin was also asked for the size: 66 proposals, median error 6.4%, none on the unmodified windows
([correction-size.md](correction-size.md)).

## Limits

- One device, one city, one year. 11 or 20 faults of each kind are few, and the intervals overlap: 90 against 94 of 120
  is not a proven difference.
- The faults are planted by the authors of the checks. Precision stays unknown, because the data has no fault labels.
- The rules were not changed after this measurement. This data had been seen before, in the earlier trials, so it is not
  an unseen set.
- Sensors of one device share the air and the weather. In a plant with weaker relations the twin would have less to
  go on.

## Reproduce

Start `python3 apps/local/workbench.py` with its own state folder, then:

```
node tools/real_data_second_looks.cjs <AirQualityUCI.csv> 1 > one.json
node tools/real_data_second_looks.cjs <AirQualityUCI.csv> 3 > three.json
node tools/real_data_second_looks.cjs --markdown one.json
```
