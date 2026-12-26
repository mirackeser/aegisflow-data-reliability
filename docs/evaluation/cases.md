# Earlier cases like this one

A person can mark a saved analysis as a real problem, a false alarm or still being checked. The page now uses those
verdicts: when a new result is ready, it looks for earlier analyses with a verdict whose findings resemble the new
ones and shows them with their verdict, note and date (`aegisflow_dr.cases`).

The *signature* of an analysis is what the engine found: one item per failing check of the baseline comparison
(`check:distribution_shift@pressure_kpa`, or `@*` for a check on the whole file) and one per candidate mechanism the
hypothesis loop supported (`mechanism:unit_change@pressure_kpa`). Two signatures are compared by their overlap: shared
items over all items. Analyses with an overlap of at least 0.5 are matches. The card lists the three best, highest
overlap first and then newest, and counts the verdicts of all matches. The signature is saved with the analysis
summary. Analyses saved before this change have none and are never matched.

This is a lookup in the person's own history, not a model. A match is not a probability that the new result is a real
problem. An earlier verdict is shown next to the result. It does not set the result's verdict or the person's own
verdict, and no correction follows from it.

Measured on 2026-12-27. Module: [`aegisflow_dr.cases_eval`](../../src/aegisflow_dr/cases_eval.py),
tests: `tests/test_cases.py` and `tests/test_cases_eval.py`.

```bash
PYTHONPATH=src python3 -m aegisflow_dr.cases_eval
```

## Setup

The fourteen scenarios of the hypothesis evaluation: eleven catalog mechanisms, a clean batch and two changes outside
the catalog. A library is built from groups 900–939. Every scenario is analysed once and given the verdict a person who
knows the scenario would give: false alarm for the clean batch and real problem for every other one. Each scenario of
groups 940–979 is then analysed and searched in that library. Library and query groups share no series. The verdict
rule, the 20% share of wrong verdicts below, the renamed columns and the group ranges were fixed before the measurement.
The 0.5 overlap was not tuned on it.

## Results

| Run | Queries answered | Same scenario at the top | Majority verdict right | Shown verdicts right |
|---|---|---|---|---|
| History as built | 520/520 (100%, [99.3, 100]) | 520/520 (100%, [99.3, 100]) | 520/520 (100%, [99.3, 100]) | 1560/1560 (100%, [99.8, 100]) |
| 20% of the verdicts wrong | 520/520 (100%, [99.3, 100]) | 520/520 (100%, [99.3, 100]) | 520/520 (100%, [99.3, 100]) | 1240/1560 (79.5%, [77.4, 81.4]) |
| Sensor columns renamed in the queries | 200/520 (38.5%, [34.4, 42.7]) | 200/200 (100%, [98.1, 100]) | 200/200 (100%, [98.1, 100]) | 600/600 (100%, [99.8, 100]) |

The 40 clean queries have no finding, so no signature. They are not searched and are not in the counts.

What the three runs show:

- **The history as built.** Every scenario has its own signature in these generated series, so the lookup returns the
  same scenario at the top every time, and all three shown matches came from it. Some scenarios also match others at
  a lower overlap: a query of group 940 had 40 matches for most scenarios, 80 for the calibration offset and the stuck
  sensor and 120 for the amplitude change, but the extra ones never reached the three shown. This shows that the
  lookup and the saved signatures work. It does not show that a real history separates faults this well. That 100%
  follows from the generator's design.
- **Wrong verdicts.** One in five library verdicts was reversed with a fixed seed. The verdict that most matches carry
  was still right for every query, because each query has at least 40 matches. The three shown examples were right in
  79.5% of cases. They are the newest matches with the same overlap, so one wrong recent verdict shows up in every
  query of that scenario. This is why the card puts the count of all verdicts first and the examples under it.
- **Renamed columns.** Named as another plant would name them (`TT101` instead of `temp_c`), the queries only found
  matches through checks on the whole file or on the time column: sampling interval, freshness, volume and duplicate
  rows. Findings on a sensor match only an analysis of a sensor with the same column name.

## Limits

- Generated series, mechanisms written by the same authors, verdicts simulated from the known scenario and the same
  three columns in every group. A real history is smaller, its verdicts come from people who can be wrong, and the
  first analyses of a new plant have nothing to match.
- The overlap counts items. It does not weigh how large a shift was, and two analyses with the same failing checks on
  the same sensors are equally alike, however different their values are.
- Verdicts are not reviewed again when the reference files change. An old false alarm stays in the count until the
  person changes or clears that verdict.
