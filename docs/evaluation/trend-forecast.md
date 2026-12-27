# Where a slow trend is heading

A sensor that drifts slowly can pass the checks file by file while its distance from the reference grows. The History
page already marked that. Module F of the 2.0 plan adds where it is heading: if the trend goes on like this, which range
the next analysis should fall in, and in about how many analyses the sensor reaches a tolerance limit
(`aegisflow_dr.forecast`).

It is **not a remaining-useful-life estimate**. The system knows neither the sensor's physical life nor any failure
labels, so it gives no date and no days. The step is one analysis, whatever time lies between two.

## How it works

Input: a sensor's distances from the reference mean (in reference standard deviations) in the analyses made against the
same reference, oldest first. The page sends at most the last 12.

1. **Is there a trend at all?** At least 5 analyses, an exact two-sided Mann-Kendall test (p ≤ 0.05) over the last 8, and a
   line that moves away from the reference.
2. **Is it a trend or one jump?** If one step between two analyses makes up more than half of the whole change,
   nothing is projected.
3. **Projection.** A least-squares line with its 90% prediction interval (Student's t), at most 5 analyses ahead. The
   limit is 2 reference standard deviations unless the person picks 1 or 3.
4. **Check on itself.** For each earlier moment where the same rule gave a projection for this sensor, the page counts
   whether the next file really fell in the interval.

When the first or second question is answered no, the page says why and projects nothing.

## Measurement

Measured on 2026-12-27. Module: [`aegisflow_dr.forecast_eval`](../../src/aegisflow_dr/forecast_eval.py), tests:
`tests/test_forecast.py` and `tests/test_forecast_eval.py`.

```bash
PYTHONPATH=src python3 -m aegisflow_dr.forecast_eval
```

40 generated processes (groups 1100–1139): three reference files and 14 new files of 400 records each. In every setting
the `temp_c` level also varies from file to file (0.15 standard deviations). After files 5 to 9 the projection is made from
the files so far and compared with the files that follow: 200 moments per setting. The settings, sizes, limit and
constants were fixed before the measurement, and it was run once with them.

| Setting | Trend projected | Next file inside the 90% interval | Error (sd) | Error of "same as the last file" (sd) |
|---|---|---|---|---|
| steady (no change) | 0/200 (0%, [0, 1.9]) | – | – | – |
| one step of 1.5 sd | 0/200 (0%, [0, 1.9]) | – | – | – |
| slow drift, 0.2 sd per file | 146/200 (73.0%, [66.5, 78.7]) | 126/146 (86.3%, [79.8, 91.0]) | 0.168 | 0.231 |
| faster drift, 0.35 sd per file | 186/200 (93.0%, [88.6, 95.8]) | 167/186 (89.8%, [84.6, 93.4]) | 0.148 | 0.358 |
| drift that starts after file 4 | 73/200 (36.5%, [30.1, 43.4]) | 64/73 (87.7%, [78.2, 93.4]) | 0.310 | 0.343 |
| random walk (no trend) | 12/200 (6.0%, [3.5, 10.2]) | 12/12 | 0.133 | 0.165 |

| Setting | Said "reaches the limit", and it did within 5 files | Within the stated range | Mean error (files) | Crossings announced beforehand |
|---|---|---|---|---|
| slow drift | 124/131 (94.7%, [89.4, 97.4]) | 121/131 (92.4%, [86.5, 95.8]) | 0.76 | 124/180 (68.9%, [61.8, 75.2]) |
| faster drift | 40/40 (100%, [91.2, 100]) | 39/40 (97.5%, [87.1, 99.6]) | 0.38 | 40/52 (76.9%, [63.9, 86.3]) |
| drift that starts after file 4 | 57/57 (100%, [93.7, 100]) | 57/57 (100%, [93.7, 100]) | 1.25 | 57/188 (30.3%, [24.2, 37.2]) |
| random walk | 0/3 | 0/3 | – | – |

What it shows:

- **It stays silent when it should.** Without a trend, or after a single step, nothing was projected.
- **When it speaks, it is usually right.** In the drift settings, 221 of 228 "reaches the limit" statements came true within
  the 5 files.
- **It is better than "same as the last file"**, clearly for a steady drift (0.148 against 0.358) and barely when the
  drift has just started (0.310 against 0.343).
- **It is late rather than early.** A drift that starts in the middle of the history is announced beforehand in only 30%
  of the moments, because the quiet files before it are still in the window.
- **A random walk can fool it**: 6% of the moments, and none of its three "reaches the limit" statements came true.

## Limits

- Generated series with one changing sensor and straight drifts, which suit a straight line. Not measured on real data.
- The moments of one process share files, so they are not independent and the intervals above are too narrow.
- The next-file intervals held 86–90% in the drift settings, at or slightly below the stated 90%.
- The order is the order in which the files were analysed. Files analysed out of order give a wrong trend.
- The projection changes nothing: no value, no verdict, no reference. It tells the person when to check the sensor.
