# How much to correct, asked of the other sensors

A30 proposes to subtract an offset. Until now it took the size from the sensor's own level: after the change minus
before. When the process moves at the same time, that movement lands in the correction. When the process moves all the
time, no flat step is seen and nothing is proposed.

`aegisflow_dr.twin_fix` asks the other sensors. The twin ([sensor-twin.md](sensor-twin.md)) knows what they lead one to
expect; measured minus expected is the *gap*, and the movement of the process is not in it.

## Rule

1. **The twin singles out one sensor, and that sensor's own explanation is a calibration offset.** The step is looked
   for in the gap, with the rules of [segments.md](segments.md): strong, a step, flat sides. The gap must not follow the
   level (a slope of at most 0.25), or the fault is a scale and not an offset. Size and first record come from the gap.
2. **Any other offset proposal of a sensor with a twin.** The gap must show the same size within 25%. If not, the two
   estimates disagree and a person decides.
3. Everything else stays as it was. Every correction is still a proposal: it is tried on a copy and a person approves it.

The rule and its limits were set on groups 1730–1769. A looser rule, which did not need the twin to single out the
sensor, corrected 11 of 40 files with two shifted sensors by a wrong amount there and was dropped.

## Generated files (groups 2230–2329, 100 files of each kind, not used before)

`PYTHONPATH=src python3 -m aegisflow_dr.correction_eval --jobs 10`

*Right* is the faulty sensor, the right operation and a size within 25% of the planted one. *Wrong* is another size, or a
subtraction for a fault that no subtraction repairs.

| New file | Right, before | Right, now | Wrong, before | Wrong, now | Healthy sensor, before | Healthy sensor, now | Median size error, now |
|---|---|---|---|---|---|---|---|
| clean | – | – | 0 | 0 | 0 | 0 | – |
| process | – | – | 0 | 0 | 0 | 0 | – |
| offset | 1/100 (0–5%) | 52/100 (42–62%) | 3 | 0 | 0 | 0 | 2.6% |
| unit | 70/100 (60–78%) | 70/100 (60–78%) | 0 | 0 | 0 | 0 | – |
| noise | – | – | 0 | 0 | 0 | 0 | – |
| stuck | – | – | 5 | 3 | 0 | 0 | – |
| gap | – | – | 0 | 0 | 0 | 0 | – |
| scattered | – | – | 0 | 0 | 0 | 0 | – |
| spike | – | – | 0 | 0 | 0 | 0 | – |
| drift | – | – | 5 | 1 | 0 | 0 | – |
| intermittent | – | – | 2 | 0 | 0 | 0 | – |
| offset_spike | 3/100 (1–8%) | 53/100 (43–62%) | 1 | 0 | 0 | 0 | 2.8% |
| replacement | – | – | 1 | 0 | 0 | 0 | – |
| two_offsets | 0/100 (0–4%) | 0/100 (0–4%) | 4 | 0 | 0 | 0 | – |
| clock | – | – | 0 | 0 | 0 | 0 | – |

Wrong proposals in all 1,500 files: 21 before, 4 now.

## Real data (UCI Air Quality, 312 planted offsets of 2 reference standard deviations)

`PYTHONPATH=src python3 tools/real_data_segments.py <AirQualityUCI.csv>`

| | Before | Now |
|---|---|---|
| Proposals | 34 | 66 |
| Within 25% of the planted size | 21 | 57 |
| Median size error (largest) | 17.9% (91%) | 6.4% (91%) |
| Start within 2 records (farthest) | 20 (57) | 49 (43) |
| Proposals on the 26 windows without a planted fault | 3 | 0 |

43 of the 66 take their size from the twin: median error 3.1%, largest 18%, all 43 within 25%. The other 23 are sensors
that the twin does not single out; their error is as large as before (median 18.0%).

## Limits

- It needs at least three related sensors. A sensor that goes with no other has no twin and is corrected as before.
- Half of the offsets still get no proposal: the sensor's own explanation is not clear enough, and a person decides.
- Two sensors that shift at once are not corrected.
- This real data was seen before the rule was written, so only the generated groups are an unseen test. The faults are
  planted; the generated ones come from the author of the rule.
