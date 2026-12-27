# When two or three faults act at once

Every other measurement of the explanation step plants one fault in one sensor. This page plants two or three at once
and asks:

1. Does the hypothesis loop still find each of them?
2. Does it name a wrong mechanism?
3. Does it stay silent when it cannot tell?

Measured on 2026-12-26 in two ways:

- the hypothesis loop on its own, with generated series;
- the analysis page's challenge mode with two secret faults, through the same endpoints as the page.

No threshold, probe or budget default was changed for or after these numbers.

## 1. The hypothesis loop (`aegisflow_dr.multifault_eval`)

Module: [`aegisflow_dr.multifault_eval`](../../src/aegisflow_dr/multifault_eval.py), test:
`tests/test_multifault_eval.py`.

```bash
PYTHONPATH=src python3 -m aegisflow_dr.multifault_eval --groups 60 --first 300
PYTHONPATH=src python3 -m aegisflow_dr.multifault_eval --groups 60 --first 400
```

### Set-up

- **Series.** The generator of the baseline evaluation. Groups 300–359, and 400–459 as a second set. The other
  evaluations use groups 0–119, so no group is shared with them. Three reference batches of 400 records, then a current
  batch of 400 records.
- **Mechanisms.** Six column mechanisms, at the sizes of the hypothesis evaluation:
  - unit ×10;
  - offset +1.5 reference sd;
  - noise to 3× reference sd;
  - stuck from record 150;
  - 100 empty values in a row;
  - 100 scattered empty values.
- **Cases per group.**
  - 1 clean file.
  - 6 single faults.
  - 15 pairs, two mechanisms on two different sensors.
  - 3 pairs on the same sensor:
    - offset + noise;
    - unit + empty run;
    - stuck + scattered empty values.
  - 20 triples, one mechanism on each of the three sensors.
  - Sensors are drawn per group and case.
- **Budget.** Every case runs twice: with the default probe budget (6) and with the largest allowed one (20).

### Metrics

T is the set of planted (mechanism, sensor) pairs.

- **Top-1**: the first-ranked hypothesis is supported and is in T.
- **Top-3**: one of T is supported among the first three.
- **All found**: every one of T is supported.
- **Wrong support**: a supported mechanism that was not planted (`genuine_change` aside).
- **Abstained**: no mechanism is supported.

### Results, groups 300–359 (groups 400–459 in brackets)

| Case kind | Cases | Top-1 | All found, budget 6 | All found, budget 20 | Wrong support | Abstained |
|---|---|---|---|---|---|---|
| clean | 60 | — | — | — | 0 (0) | 60 (60) |
| one fault | 360 | 360 (360) | 360 (360) | 360 (360) | 0 (0) | 0 (0) |
| two faults, two sensors | 900 | 900 (900) | 899 (900) | 899 (900) | 0 (0) | 0 (0) |
| two faults, one sensor | 180 | 120 (120) | 66 (63) | 66 (63) | 0 (0) | 60 (60) |
| three faults, three sensors | 1,200 | 1,200 (1,200) | 847 (848) | 1,197 (1,199) | 0 (0) | 0 (0) |

The pairs on one sensor, case by case, with the default budget:

| Same sensor | Result in both sets of groups |
|---|---|
| unit + empty run | both found, 60 of 60 |
| offset + noise | abstained, 60 of 60: the spread probe refutes both candidates, and nothing else is supported |
| stuck + scattered empty values | stuck found 60 of 60; the scattered empty values found 6 of 60 (3 of 60 in the second set) |

### What it shows

- **Two faults on two sensors** are explained as well as one fault: both found in 899 of 900 cases, and 900 of 900 in
  the second set. No wrong mechanism was supported. The probes read one sensor at a time, so a fault on another sensor
  does not disturb them.
- **No wrong explanation in 2,640 cases with a fault, in either set.** When the loop cannot explain something, it
  leaves the hypothesis open or refuted. It does not pick another mechanism.
- **Offset and noise on one sensor** end with nothing supported in all 120 cases. The page then shows "No candidate
  supported". It does not name a wrong one. This is the abstention the design asks for, not an explanation.
- **Three faults with the default budget of 6 probes:** all three are found in 847 of 1,200 cases (848 in the second
  set). With a budget of 20 the figure is 1,197 (1,199), so the budget runs out, not the probes. The cases that fall
  short are those with a stuck sensor and two faults that each need their own probe, for example unit + offset +
  stuck: 0 of 60. The stuck-sensor probe comes after them in the probe order. The record then ends with "Stopped: the
  probe budget is used up" and leaves the stuck hypothesis open, not wrong.
- **Top-1 and top-3 are 100% wherever something was supported.** They are high because no wrong mechanism competed,
  not because the ranking was tested. The ranking is tested where a change outside the catalog makes a wrong mechanism
  win. One example is the sign flip in the [hypothesis evaluation](hypotheses.md), where `calibration_offset` is
  supported.

## 2. The challenge mode with two secret faults

On the analysis page, **Challenge the system** now has a **Faults** choice: one fault, or two. With two, the second
fault is always secret and is always put on another sensor. Each fault is scored on its own: found, right explanation
and, for offsets and unit errors, the start within 5 records. One more question is asked once: no sensor named outside
the two planted ones.

Tool: [`tools/challenge_trial.cjs`](../../tools/challenge_trial.cjs), with the page's own planting and scoring, at
normal sensitivity:

```bash
node tools/challenge_trial.cjs 20261228 120 2 > challenge2.json
node tools/challenge_trial.cjs --markdown < challenge2.json
```

The challenge drew from eight fault kinds at the time. It has eleven since 2026-12-27, so these seeds now give other
rounds; the newer two-fault measurement is in [challenge.md](challenge.md).

120 rounds per seed. Every fault is counted under its own kind:

| Fault kind | Seed 20261228: found | right explanation | Seed 40000000: found | right explanation |
|---|---|---|---|---|
| offset | 27/27 | 20/27 | 38/38 | 32/38 |
| unit | 27/27 | 27/27 | 28/28 | 28/28 |
| noise | 35/35 | 11/35 | 35/35 | 19/35 |
| stuck | 24/24 | 21/24 | 23/23 | 21/23 |
| gap | 17/24 | 16/24 | 19/23 | 18/23 |
| scattered | 28/43 | 28/43 | 30/41 | 30/41 |
| spike | 30/30 | 30/30 | 27/27 | 27/27 |
| drift | 30/30 | 30/30 | 25/25 | 25/25 |
| **all faults** | **218/240 (91%)** | **183/240 (76%)** | **225/240 (94%)** | **200/240 (83%)** |

The other figures for each seed:

| | Seed 20261228 | Seed 40000000 |
|---|---|---|
| Both faults found | 98/120 | 105/120 |
| Start within 5 records | 54/54 | 66/66 |
| Rounds that named a sensor outside the two planted ones | 0 | 0 |
| Points | 553/654 | 596/666 |
| The unmodified healthy file | names no sensor | names no sensor |

**Compared with one fault.** The single-fault rounds of the [challenge measurement](challenge.md), on the same seeds,
found the fault in 90% and 94% of rounds and explained it in 76% and 83%. With a second fault on another sensor the rates
per fault are about the same: 91% and 94% found, 76% and 83% explained. Every fault that was missed is an empty run
(11) or scattered empty values (26). These are the same small empty stretches the single-fault measurement misses.

## Limits

- Generated and synthetic data only. The mechanisms and the probes were written by the same authors. Success measures
  internal consistency, not diagnosis on a real plant.
- One injection size per mechanism, far from the thresholds. Smaller faults are not swept here.
- The challenge mode puts the second fault on another sensor. Two faults on one sensor are measured only in part 1.
- In the same-sensor and three-fault cases, the cases of one group share one baseline, so the rates are not
  independent of each other.
- The probe budget was not raised. The three-fault result suggests a budget that grows with the number of sensors to
  probe. Such a change would be a design change, and it would need a fresh set of groups to be measured.
