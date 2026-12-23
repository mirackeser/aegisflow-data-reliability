# Change points, drift and corrections: experiment (segments-v1)

The full tables behind `docs/final/EXPERIMENTAL_EVALUATION.md`, as `tools/experiment_report.py` printed them. Nothing in
this page was edited by hand except the headings and the notes in italics.

Synthetic files from `tools/segment_experiment.cjs`: 336 hourly records, two sensors (s1 gets the fault, s2 never does),
noise 0.5 / 1 / 2, a daily cycle of period 24 or 48 or none, offsets of 0.5 / 1 / 2 / 3 starting at record 84, 168 or
252, drifts of 2 / 4 from the start or the middle, and seven other kinds. Methods: `range` (outside the reference
min-max), `three_sigma` (outside the reference mean ± 3 sd), `aegis` (any finding of the existing checks), `aegis_problem`
(only definite problems), `segments` (a strong change point or drift from A20) and `aegis_plus` (aegis or segments).

**Sets.** `development` (seed 20261222) was used to build and tune. `held_out` (20261223) and `period_mismatch`
(20261224) were run once after the code was frozen (v1); they showed wrong automatic corrections, so the correction
rule was changed (flat sides, quarters) and the final numbers come from two new sets never seen before: `held_out_2`
(20261225) and `period_mismatch_2` (20261226). Both v1 results are kept below.

Reproduce (the experiment needs its own server; an analysis made in a browser on the same server replaces the shared
baseline):

```bash
python3 apps/local/workbench.py --state-dir /tmp/aegis-deney --port 8799
AEGIS_BASE=http://127.0.0.1:8799 node tools/segment_experiment.cjs held_out_2 /tmp/files-held_out_2 > held_out_2.json
PYTHONPATH=src python3 tools/correction_quality.py /tmp/files-held_out_2 held_out_2.json > cq-held_out_2.json
python3 tools/experiment_report.py held_out_2.json cq-held_out_2.json
```

## Final: held_out_2 (unseen)


| method | TP | FN | FP | TN | precision | recall | F1 | FPR | false alarm on untouched s2 |
|---|---|---|---|---|---|---|---|---|---|
| range | 392 | 94 | 38 | 52 | 0.912 | 0.807 | 0.856 | 0.422 | 0.708 |
| three_sigma | 361 | 125 | 44 | 46 | 0.891 | 0.743 | 0.810 | 0.489 | 0.000 |
| aegis | 267 | 219 | 0 | 90 | 1.000 | 0.549 | 0.709 | 0.000 | 0.031 |
| aegis_problem | 250 | 236 | 0 | 90 | 1.000 | 0.514 | 0.679 | 0.000 | 0.031 |
| segments | 311 | 175 | 0 | 90 | 1.000 | 0.640 | 0.780 | 0.000 | 0.000 |
| aegis_plus | 381 | 105 | 0 | 90 | 1.000 | 0.784 | 0.879 | 0.000 | 0.031 |

Files flagged, per kind (healthy: false alarms):

| kind | n | range | three_sigma | aegis | aegis_problem | segments | aegis_plus |
|---|---|---|---|---|---|---|---|
| healthy | 90 | 38 | 44 | 0 | 0 | 0 | 0 |
| offset | 216 | 186 | 161 | 98 | 90 | 166 | 167 |
| drift | 144 | 132 | 124 | 79 | 70 | 124 | 124 |
| spike | 18 | 18 | 18 | 18 | 18 | 0 | 18 |
| stuck | 18 | 10 | 9 | 18 | 18 | 3 | 18 |
| unit | 18 | 18 | 18 | 18 | 18 | 18 | 18 |
| dropout | 18 | 6 | 9 | 18 | 18 | 0 | 18 |
| duplicate | 18 | 4 | 6 | 18 | 18 | 0 | 18 |
| missing_values | 18 | 11 | 10 | 0 | 0 | 0 | 0 |
| timestamp_irregular | 18 | 7 | 6 | 0 | 0 | 0 | 0 |

Change point evidence (s1) per kind: how often A20 reports a strong level change or drift, and the period check:

| kind | n | strong change | strong drift | uncertain | period check |
|---|---|---|---|---|---|
| healthy | 90 | 0 | 0 | 0 | matches 40, none 50 |
| offset | 216 | 166 | 0 | 0 | matches 96, none 120 |
| drift | 144 | 123 | 49 | 0 | matches 64, none 80 |
| spike | 18 | 0 | 0 | 0 | matches 8, none 10 |
| stuck | 18 | 3 | 0 | 0 | matches 8, none 10 |
| unit | 18 | 18 | 0 | 0 | matches 8, none 10 |
| dropout | 18 | 0 | 0 | 0 | matches 8, none 10 |
| duplicate | 18 | 0 | 0 | 0 | matches 8, none 10 |
| missing_values | 18 | 0 | 0 | 0 | matches 8, none 10 |
| timestamp_irregular | 18 | 0 | 0 | 0 | matches 8, none 10 |

Offsets, located start against the planted start (records; positive = later):

| offsets | located | median signed error | median absolute | within 2 | within 10 | largest |
|---|---|---|---|---|---|---|
| 216 | 166 | 0.0 | 0.0 | 128 | 154 | 43 |

Offsets flagged by size:

| size | n | range | three_sigma | aegis | aegis_problem | segments | aegis_plus |
|---|---|---|---|---|---|---|---|
| 0.5 | 54 | 36 | 27 | 4 | 3 | 20 | 21 |
| 1 | 54 | 45 | 27 | 16 | 10 | 38 | 38 |
| 2 | 54 | 52 | 53 | 36 | 36 | 54 | 54 |
| 3 | 54 | 53 | 54 | 42 | 41 | 54 | 54 |

Offsets flagged by noise:

| noise | n | range | three_sigma | aegis | aegis_problem | segments | aegis_plus |
|---|---|---|---|---|---|---|---|
| 0.5 | 72 | 68 | 47 | 43 | 39 | 72 | 72 |
| 1 | 72 | 60 | 52 | 33 | 29 | 56 | 57 |
| 2 | 72 | 58 | 62 | 22 | 22 | 38 | 38 |

Offsets flagged by start:

| start | n | range | three_sigma | aegis | aegis_problem | segments | aegis_plus |
|---|---|---|---|---|---|---|---|
| 84 | 72 | 66 | 55 | 50 | 45 | 54 | 55 |
| 168 | 72 | 66 | 53 | 40 | 38 | 55 | 55 |
| 252 | 72 | 54 | 53 | 8 | 7 | 57 | 57 |

Offsets flagged by cycle_period:

| cycle_period | n | range | three_sigma | aegis | aegis_problem | segments | aegis_plus |
|---|---|---|---|---|---|---|---|
| 24 | 72 | 57 | 41 | 28 | 25 | 55 | 55 |
| 48 | 72 | 66 | 48 | 29 | 25 | 54 | 54 |
| none | 72 | 63 | 72 | 41 | 40 | 57 | 58 |

Correction (A30 proposal, A31 trial on a copy), on s1:

| kind | n | corrected automatically | sent to a person (reason: count) |
|---|---|---|---|
| healthy | 90 | 0 | - |
| offset | 216 | 60 | gradual_change: 30 |
| drift | 144 | 0 | gradual_change: 69, not_whole_file: 1 |
| spike | 18 | 0 | - |
| stuck | 18 | 0 | - |
| unit | 18 | 0 | - |
| dropout | 18 | 0 | not_correctable: 18 |
| duplicate | 18 | 0 | - |
| missing_values | 18 | 0 | - |
| timestamp_irregular | 18 | 0 | - |

Planted offsets that were corrected: estimate against the planted size, and what is left record by record against the file without the fault:

| group | n | median abs value error | largest | median abs start error | largest | mean residual (median) | mean abs residual (median) |
|---|---|---|---|---|---|---|---|
| all | 60 | 0.041 | 0.180 | 0.0 | 1 | 0.002 | 0.021 |
| period none | 26 | 0.042 | 0.133 | 0.0 | 1 | -0.003 | 0.021 |
| noise 0.5 | 36 | 0.028 | 0.084 | 0.0 | 1 | 0.004 | 0.016 |
| size 1 | 7 | 0.022 | 0.084 | 0 | 1 | 0.001 | 0.019 |
| start 84 | 28 | 0.037 | 0.180 | 0.0 | 1 | 0.002 | 0.028 |
| size 2 | 24 | 0.061 | 0.133 | 0.0 | 0 | -0.019 | 0.042 |
| size 3 | 29 | 0.026 | 0.180 | 0 | 1 | 0.007 | 0.015 |
| start 168 | 25 | 0.044 | 0.133 | 0 | 0 | 0.003 | 0.022 |
| start 252 | 7 | 0.033 | 0.109 | 0 | 1 | 0.001 | 0.008 |
| period 24 | 18 | 0.031 | 0.180 | 0.0 | 0 | 0.006 | 0.018 |
| period 48 | 16 | 0.042 | 0.147 | 0.0 | 1 | 0.008 | 0.025 |
| noise 1 | 24 | 0.078 | 0.180 | 0.0 | 1 | -0.009 | 0.043 |

Largest error: planted 3 from record 85 (noise 1, period 24); estimated 2.819655 from record 85; before {'mean': 22.2377, 'sd': 1.9471, 'median': 22.173, 'mean_minus_reference': 2.3142}, after {'mean': 20.123, 'sd': 1.5934, 'median': 20.1132, 'mean_minus_reference': 0.1995}.

Integrity over 60 automatic corrections: other sensor and time column unchanged in every copy: True; records before the correction's start unchanged: True; finding cleared in the trial: 60; still flagged: 0. File SHA-256 read from disk before and after the chain unchanged in all 576 cases: True; the trial's own before/after hash reports no change: True.

## Final: period_mismatch_2 (unseen; the new file's cycle is 30 records, the references' 24)


| method | TP | FN | FP | TN | precision | recall | F1 | FPR | false alarm on untouched s2 |
|---|---|---|---|---|---|---|---|---|---|
| range | 15 | 0 | 27 | 3 | 0.357 | 1.000 | 0.526 | 0.900 | 0.800 |
| three_sigma | 11 | 4 | 5 | 25 | 0.688 | 0.733 | 0.710 | 0.167 | 0.000 |
| aegis | 10 | 5 | 0 | 30 | 1.000 | 0.667 | 0.800 | 0.000 | 0.022 |
| aegis_problem | 10 | 5 | 0 | 30 | 1.000 | 0.667 | 0.800 | 0.000 | 0.000 |
| segments | 3 | 12 | 0 | 30 | 1.000 | 0.200 | 0.333 | 0.000 | 0.000 |
| aegis_plus | 10 | 5 | 0 | 30 | 1.000 | 0.667 | 0.800 | 0.000 | 0.022 |

Files flagged, per kind (healthy: false alarms):

| kind | n | range | three_sigma | aegis | aegis_problem | segments | aegis_plus |
|---|---|---|---|---|---|---|---|
| healthy | 30 | 27 | 5 | 0 | 0 | 0 | 0 |
| offset | 9 | 9 | 6 | 5 | 5 | 1 | 5 |
| drift | 6 | 6 | 5 | 5 | 5 | 2 | 5 |

Change point evidence (s1) per kind: how often A20 reports a strong level change or drift, and the period check:

| kind | n | strong change | strong drift | uncertain | period check |
|---|---|---|---|---|---|
| healthy | 30 | 0 | 0 | 20 | differs 20, none 10 |
| offset | 9 | 1 | 0 | 6 | differs 6, none 3 |
| drift | 6 | 2 | 1 | 4 | differs 4, none 2 |

Offsets, located start against the planted start (records; positive = later):

| offsets | located | median signed error | median absolute | within 2 | within 10 | largest |
|---|---|---|---|---|---|---|
| 9 | 1 | 12 | 12 | 0 | 0 | 12 |

Offsets flagged by size:

| size | n | range | three_sigma | aegis | aegis_problem | segments | aegis_plus |
|---|---|---|---|---|---|---|---|
| 1 | 3 | 3 | 0 | 0 | 0 | 0 | 0 |
| 2 | 3 | 3 | 3 | 2 | 2 | 0 | 2 |
| 3 | 3 | 3 | 3 | 3 | 3 | 1 | 3 |

Offsets flagged by noise:

| noise | n | range | three_sigma | aegis | aegis_problem | segments | aegis_plus |
|---|---|---|---|---|---|---|---|
| 0.5 | 3 | 3 | 2 | 2 | 2 | 0 | 2 |
| 1 | 3 | 3 | 2 | 2 | 2 | 0 | 2 |
| 2 | 3 | 3 | 2 | 1 | 1 | 1 | 1 |

Offsets flagged by start:

| start | n | range | three_sigma | aegis | aegis_problem | segments | aegis_plus |
|---|---|---|---|---|---|---|---|
| 168 | 9 | 9 | 6 | 5 | 5 | 1 | 5 |

Offsets flagged by cycle_period:

| cycle_period | n | range | three_sigma | aegis | aegis_problem | segments | aegis_plus |
|---|---|---|---|---|---|---|---|
| 30 | 9 | 9 | 6 | 5 | 5 | 1 | 5 |

Correction (A30 proposal, A31 trial on a copy), on s1:

| kind | n | corrected automatically | sent to a person (reason: count) |
|---|---|---|---|
| healthy | 30 | 0 | - |
| offset | 9 | 0 | change_point_uncertain: 4, gradual_change: 1 |
| drift | 6 | 0 | change_point_uncertain: 3, gradual_change: 2 |

Integrity over 0 automatic corrections: other sensor and time column unchanged in every copy: True; records before the correction's start unchanged: True; finding cleared in the trial: 0; still flagged: 0. File SHA-256 read from disk before and after the chain unchanged in all 45 cases: True; the trial's own before/after hash reports no change: True.

## Development (used for tuning; not a result)


| method | TP | FN | FP | TN | precision | recall | F1 | FPR | false alarm on untouched s2 |
|---|---|---|---|---|---|---|---|---|---|
| range | 433 | 53 | 66 | 24 | 0.868 | 0.891 | 0.879 | 0.733 | 0.856 |
| three_sigma | 317 | 169 | 34 | 56 | 0.903 | 0.652 | 0.757 | 0.378 | 0.000 |
| aegis | 275 | 211 | 0 | 90 | 1.000 | 0.566 | 0.723 | 0.000 | 0.035 |
| aegis_problem | 256 | 230 | 0 | 90 | 1.000 | 0.527 | 0.690 | 0.000 | 0.031 |
| segments | 314 | 172 | 0 | 90 | 1.000 | 0.646 | 0.785 | 0.000 | 0.000 |
| aegis_plus | 391 | 95 | 0 | 90 | 1.000 | 0.805 | 0.892 | 0.000 | 0.035 |

Files flagged, per kind (healthy: false alarms):

| kind | n | range | three_sigma | aegis | aegis_problem | segments | aegis_plus |
|---|---|---|---|---|---|---|---|
| healthy | 90 | 66 | 34 | 0 | 0 | 0 | 0 |
| offset | 216 | 200 | 148 | 88 | 85 | 171 | 172 |
| drift | 144 | 140 | 110 | 92 | 77 | 120 | 124 |
| spike | 18 | 18 | 18 | 18 | 17 | 0 | 18 |
| stuck | 18 | 8 | 1 | 18 | 18 | 4 | 18 |
| unit | 18 | 18 | 18 | 18 | 18 | 18 | 18 |
| dropout | 18 | 10 | 6 | 18 | 18 | 1 | 18 |
| duplicate | 18 | 16 | 7 | 18 | 18 | 0 | 18 |
| missing_values | 18 | 8 | 3 | 5 | 5 | 0 | 5 |
| timestamp_irregular | 18 | 15 | 6 | 0 | 0 | 0 | 0 |

Change point evidence (s1) per kind: how often A20 reports a strong level change or drift, and the period check:

| kind | n | strong change | strong drift | uncertain | period check |
|---|---|---|---|---|---|
| healthy | 90 | 0 | 0 | 0 | matches 40, none 50 |
| offset | 216 | 171 | 0 | 0 | matches 96, none 120 |
| drift | 144 | 119 | 52 | 0 | matches 64, none 80 |
| spike | 18 | 0 | 0 | 0 | matches 8, none 10 |
| stuck | 18 | 4 | 0 | 0 | matches 8, none 10 |
| unit | 18 | 18 | 0 | 0 | matches 8, none 10 |
| dropout | 18 | 1 | 0 | 0 | matches 8, none 10 |
| duplicate | 18 | 0 | 0 | 0 | matches 8, none 10 |
| missing_values | 18 | 0 | 0 | 0 | matches 8, none 10 |
| timestamp_irregular | 18 | 0 | 0 | 0 | matches 8, none 10 |

Offsets, located start against the planted start (records; positive = later):

| offsets | located | median signed error | median absolute | within 2 | within 10 | largest |
|---|---|---|---|---|---|---|
| 216 | 171 | 0 | 0 | 128 | 155 | 37 |

Offsets flagged by size:

| size | n | range | three_sigma | aegis | aegis_problem | segments | aegis_plus |
|---|---|---|---|---|---|---|---|
| 0.5 | 54 | 44 | 17 | 3 | 3 | 28 | 28 |
| 1 | 54 | 49 | 29 | 11 | 9 | 36 | 36 |
| 2 | 54 | 53 | 49 | 32 | 32 | 53 | 54 |
| 3 | 54 | 54 | 53 | 42 | 41 | 54 | 54 |

Offsets flagged by noise:

| noise | n | range | three_sigma | aegis | aegis_problem | segments | aegis_plus |
|---|---|---|---|---|---|---|---|
| 0.5 | 72 | 69 | 47 | 41 | 38 | 72 | 72 |
| 1 | 72 | 65 | 45 | 28 | 28 | 64 | 64 |
| 2 | 72 | 66 | 56 | 19 | 19 | 35 | 36 |

Offsets flagged by start:

| start | n | range | three_sigma | aegis | aegis_problem | segments | aegis_plus |
|---|---|---|---|---|---|---|---|
| 84 | 72 | 62 | 50 | 46 | 44 | 54 | 55 |
| 168 | 72 | 70 | 53 | 33 | 33 | 59 | 59 |
| 252 | 72 | 68 | 45 | 9 | 8 | 58 | 58 |

Offsets flagged by cycle_period:

| cycle_period | n | range | three_sigma | aegis | aegis_problem | segments | aegis_plus |
|---|---|---|---|---|---|---|---|
| 24 | 72 | 69 | 39 | 25 | 22 | 57 | 57 |
| 48 | 72 | 63 | 43 | 24 | 24 | 57 | 58 |
| none | 72 | 68 | 66 | 39 | 39 | 57 | 57 |

Correction (A30 proposal, A31 trial on a copy), on s1:

| kind | n | corrected automatically | sent to a person (reason: count) |
|---|---|---|---|
| healthy | 90 | 0 | - |
| offset | 216 | 54 | gradual_change: 30, not_whole_file: 1 |
| drift | 144 | 0 | gradual_change: 74, not_whole_file: 3 |
| spike | 18 | 0 | - |
| stuck | 18 | 0 | - |
| unit | 18 | 0 | - |
| dropout | 18 | 0 | not_correctable: 18 |
| duplicate | 18 | 0 | - |
| missing_values | 18 | 0 | not_correctable: 5 |
| timestamp_irregular | 18 | 0 | - |

Planted offsets that were corrected: estimate against the planted size, and what is left record by record against the file without the fault:

| group | n | median abs value error | largest | median abs start error | largest | mean residual (median) | mean abs residual (median) |
|---|---|---|---|---|---|---|---|
| all | 54 | 0.052 | 0.232 | 0.0 | 4 | -0.020 | 0.029 |
| period none | 24 | 0.037 | 0.200 | 0.0 | 4 | -0.013 | 0.023 |
| noise 0.5 | 30 | 0.032 | 0.103 | 0.0 | 1 | -0.016 | 0.020 |
| size 2 | 24 | 0.073 | 0.232 | 0.0 | 4 | -0.032 | 0.039 |
| start 84 | 23 | 0.036 | 0.200 | 0 | 2 | -0.020 | 0.028 |
| size 3 | 28 | 0.040 | 0.200 | 0.0 | 1 | -0.017 | 0.025 |
| size 1 | 2 | 0.007 | 0.011 | 0.0 | 0 | -0.002 | 0.003 |
| start 168 | 25 | 0.081 | 0.232 | 0 | 4 | -0.035 | 0.040 |
| start 252 | 6 | 0.064 | 0.137 | 0.0 | 1 | -0.007 | 0.019 |
| period 24 | 16 | 0.096 | 0.232 | 0.0 | 3 | -0.044 | 0.048 |
| period 48 | 14 | 0.056 | 0.117 | 0.0 | 2 | -0.028 | 0.036 |
| noise 1 | 23 | 0.103 | 0.232 | 0 | 4 | -0.040 | 0.054 |
| noise 2 | 1 | 0.086 | 0.086 | 1 | 1 | -0.052 | 0.052 |

Largest error: planted 2 from record 169 (noise 1, period 24); estimated 2.231554 from record 169; before {'mean': 21.0087, 'sd': 2.0112, 'median': 21.061, 'mean_minus_reference': 1.0091}, after {'mean': 19.8929, 'sd': 1.6733, 'median': 19.8562, 'mean_minus_reference': -0.1067}.

Integrity over 54 automatic corrections: other sensor and time column unchanged in every copy: True; records before the correction's start unchanged: True; finding cleared in the trial: 54; still flagged: 0. File SHA-256 read from disk before and after the chain unchanged in all 576 cases: True; the trial's own before/after hash reports no change: True.

## First held-out run, v1 (superseded; kept because it showed the faults that were fixed)

*Two drifts were corrected as offsets and the largest start error was 84 records. The correction rule was then
tightened, and new unseen sets were drawn.*


| method | TP | FN | FP | TN | precision | recall | F1 | FPR | false alarm on untouched s2 |
|---|---|---|---|---|---|---|---|---|---|
| range | 437 | 49 | 65 | 25 | 0.871 | 0.899 | 0.885 | 0.722 | 0.715 |
| three_sigma | 323 | 163 | 26 | 64 | 0.926 | 0.665 | 0.774 | 0.289 | 0.000 |
| aegis | 273 | 213 | 7 | 83 | 0.975 | 0.562 | 0.713 | 0.078 | 0.087 |
| aegis_problem | 256 | 230 | 3 | 87 | 0.988 | 0.527 | 0.687 | 0.033 | 0.031 |
| segments | 312 | 174 | 0 | 90 | 1.000 | 0.642 | 0.782 | 0.000 | 0.009 |
| aegis_plus | 395 | 91 | 7 | 83 | 0.983 | 0.813 | 0.890 | 0.078 | 0.095 |

Files flagged, per kind (healthy: false alarms):

| kind | n | range | three_sigma | aegis | aegis_problem | segments | aegis_plus |
|---|---|---|---|---|---|---|---|
| healthy | 90 | 65 | 26 | 7 | 3 | 0 | 7 |
| offset | 216 | 195 | 150 | 93 | 87 | 171 | 174 |
| drift | 144 | 136 | 108 | 80 | 71 | 119 | 121 |
| spike | 18 | 18 | 18 | 16 | 15 | 0 | 16 |
| stuck | 18 | 13 | 6 | 18 | 18 | 4 | 18 |
| unit | 18 | 18 | 18 | 18 | 18 | 18 | 18 |
| dropout | 18 | 14 | 8 | 18 | 18 | 0 | 18 |
| duplicate | 18 | 15 | 3 | 18 | 18 | 0 | 18 |
| missing_values | 18 | 13 | 8 | 12 | 11 | 0 | 12 |
| timestamp_irregular | 18 | 15 | 4 | 0 | 0 | 0 | 0 |

Change point evidence (s1) per kind: how often A20 reports a strong level change or drift, and the period check:

| kind | n | strong change | strong drift | uncertain | period check |
|---|---|---|---|---|---|
| healthy | 90 | 0 | 0 | 0 | matches 40, none 50 |
| offset | 216 | 171 | 0 | 0 | matches 96, none 120 |
| drift | 144 | 119 | 50 | 0 | matches 64, none 80 |
| spike | 18 | 0 | 0 | 0 | matches 7, none 10, not_found 1 |
| stuck | 18 | 4 | 0 | 0 | matches 6, none 10, not_found 2 |
| unit | 18 | 18 | 0 | 0 | matches 8, none 10 |
| dropout | 18 | 0 | 0 | 0 | matches 8, none 10 |
| duplicate | 18 | 0 | 0 | 0 | matches 8, none 10 |
| missing_values | 18 | 0 | 0 | 0 | matches 8, none 10 |
| timestamp_irregular | 18 | 0 | 0 | 0 | matches 8, none 10 |

Offsets, located start against the planted start (records; positive = later):

| offsets | located | median signed error | median absolute | within 2 | within 10 | largest |
|---|---|---|---|---|---|---|
| 216 | 171 | 0 | 0 | 119 | 150 | 156 |

Offsets flagged by size:

| size | n | range | three_sigma | aegis | aegis_problem | segments | aegis_plus |
|---|---|---|---|---|---|---|---|
| 0.5 | 54 | 43 | 22 | 4 | 2 | 23 | 25 |
| 1 | 54 | 48 | 23 | 15 | 11 | 41 | 41 |
| 2 | 54 | 50 | 51 | 33 | 33 | 53 | 54 |
| 3 | 54 | 54 | 54 | 41 | 41 | 54 | 54 |

Offsets flagged by noise:

| noise | n | range | three_sigma | aegis | aegis_problem | segments | aegis_plus |
|---|---|---|---|---|---|---|---|
| 0.5 | 72 | 71 | 46 | 41 | 38 | 72 | 72 |
| 1 | 72 | 65 | 52 | 32 | 30 | 58 | 59 |
| 2 | 72 | 59 | 52 | 20 | 19 | 41 | 43 |

Offsets flagged by start:

| start | n | range | three_sigma | aegis | aegis_problem | segments | aegis_plus |
|---|---|---|---|---|---|---|---|
| 84 | 72 | 68 | 54 | 50 | 44 | 53 | 56 |
| 168 | 72 | 66 | 53 | 34 | 34 | 58 | 58 |
| 252 | 72 | 61 | 43 | 9 | 9 | 60 | 60 |

Offsets flagged by cycle_period:

| cycle_period | n | range | three_sigma | aegis | aegis_problem | segments | aegis_plus |
|---|---|---|---|---|---|---|---|
| 24 | 72 | 65 | 43 | 28 | 24 | 54 | 56 |
| 48 | 72 | 63 | 42 | 25 | 23 | 59 | 60 |
| none | 72 | 67 | 65 | 40 | 40 | 58 | 58 |

Correction (A30 proposal, A31 trial on a copy), on s1:

| kind | n | corrected automatically | sent to a person (reason: count) |
|---|---|---|---|
| healthy | 90 | 0 | - |
| offset | 216 | 66 | gradual_change: 21 |
| drift | 144 | 2 | gradual_change: 67 |
| spike | 18 | 0 | - |
| stuck | 18 | 0 | - |
| unit | 18 | 0 | - |
| dropout | 18 | 0 | not_correctable: 18 |
| duplicate | 18 | 0 | - |
| missing_values | 18 | 0 | not_correctable: 10 |
| timestamp_irregular | 18 | 0 | - |

Planted offsets that were corrected: estimate against the planted size, and what is left record by record against the file without the fault:

| group | n | median abs value error | largest | median abs start error | largest | mean residual (median) | mean abs residual (median) |
|---|---|---|---|---|---|---|---|
| all | 66 | 0.061 | 0.779 | 0.0 | 84 | 0.006 | 0.035 |
| period none | 29 | 0.084 | 0.399 | 0 | 7 | 0.012 | 0.036 |
| noise 0.5 | 33 | 0.044 | 0.163 | 0 | 1 | 0.005 | 0.027 |
| size 1 | 5 | 0.086 | 0.197 | 1 | 3 | 0.013 | 0.034 |
| start 84 | 29 | 0.084 | 0.565 | 0 | 84 | 0.013 | 0.064 |
| size 2 | 27 | 0.056 | 0.565 | 0 | 84 | 0.004 | 0.033 |
| size 3 | 34 | 0.065 | 0.779 | 0.0 | 9 | 0.010 | 0.045 |
| start 168 | 29 | 0.051 | 0.779 | 0 | 7 | 0.013 | 0.026 |
| start 252 | 8 | 0.086 | 0.399 | 0.0 | 1 | -0.009 | 0.023 |
| period 24 | 21 | 0.061 | 0.779 | 0 | 84 | 0.013 | 0.046 |
| period 48 | 16 | 0.043 | 0.152 | 0.0 | 2 | 0.005 | 0.032 |
| noise 1 | 25 | 0.107 | 0.399 | 0 | 7 | 0.013 | 0.059 |
| noise 2 | 8 | 0.168 | 0.779 | 1.0 | 84 | 0.067 | 0.123 |

Largest error: planted 3 from record 169 (noise 2, period 24); estimated 3.779227 from record 170; before {'mean': 21.4503, 'sd': 3.1216, 'median': 21.5165, 'mean_minus_reference': 1.2865}, after {'mean': 19.5719, 'sd': 2.4847, 'median': 19.6918, 'mean_minus_reference': -0.5919}.

Integrity over 68 automatic corrections: other sensor and time column unchanged in every copy: True; records before the correction's start unchanged: True; finding cleared in the trial: 68; still flagged: 0. File SHA-256 read from disk before and after the chain unchanged in all 576 cases: True; the trial's own before/after hash reports no change: True.
