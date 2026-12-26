# Is a broken relation put down to the right sensor?

When the window check finds that two sensors stopped moving together, the page now says what the single-sensor
checks found on each of the two sensors (`aegisflow_dr.relations.attribute`). There are three answers:

- **One sensor's fault** (`sensor`): a fixed probe supports a mechanism, such as more noise or a unit error, on one of
  the two sensors. The page says to check that sensor first.
- **A single-sensor finding without a mechanism** (`flagged`): one of the two sensors has a finding of its own, for
  example a strong change point, but no fixed probe supports a mechanism for it.
- **Nothing on either sensor** (`between`): what changed is the relation, the time alignment of the two sensors or the
  process. The page says that these data cannot tell which. For a broken declared rule it says to review the rule and
  the process before the sensors.

The workbench computes this in the segments request, from the same hypothesis record the investigation gives for the
same "as of" time. The rule has no threshold of its own.

Measured on 2026-12-26. Module: [`aegisflow_dr.attribution_eval`](../../src/aegisflow_dr/attribution_eval.py), test:
`tests/test_attribution_eval.py`.

```bash
PYTHONPATH=src python3 -m aegisflow_dr.attribution_eval --seed 20261228
PYTHONPATH=src python3 -m aegisflow_dr.attribution_eval --seed 40000000
```

## Set-up

- **Files.** The generator of the [relation benchmark](relations-benchmark.md), 40 groups per seed. A group has one
  reference file and a new file of 400 records per variant. `pressure_kpa` follows `temp_c`; `flow_lpm` is unrelated.
- **Variants.** Each has a known *changed sensor*:

  | Variant | What was changed | Changed sensor |
  |---|---|---|
  | `decouple_all`, `decouple_late` | pressure follows another temperature path, from record 1 or a record in 101–300 | pressure_kpa |
  | `lag_8`, `lag_20` | pressure is recorded 8 or 20 records late | none: the time alignment |
  | `noise_pressure` | from a record in 101–300, noise of sd 4 added to pressure | pressure_kpa |
  | `noise_temp` | from a record in 101–300, noise of sd 2 added to temp | temp_c |
  | `unit_pressure` | from a record in 101–300, pressure × 10 | pressure_kpa |

- **Scored files.** Only files where the window check names the temp–pressure break.
- **Metrics.**
  - *Points to the changed sensor*: the sensors named, with a mechanism or a finding, are exactly the changed sensor.
    For a lag, no sensor is named.
  - *Wrong blame*: a supported mechanism on a sensor that was not changed. For a decoupling or a lag, any supported
    mechanism counts as wrong blame, because no catalog mechanism describes them.

**A change before the measurement.** The first scoring expected "nothing on either sensor" for every relation fault. A
five-group trial showed that in a decoupling the change point check rightly marks pressure, the sensor whose series
changed. The scoring was replaced by the one above before the full run. No threshold was changed.

## Results

Seed 20261228 (seed 40000000 in brackets):

| Variant | Break named | Points to the changed sensor | Wrong blame | Answers |
|---|---|---|---|---|
| decouple_all | 40 (40) | 30/40 (31/40) | 0 (0) | 30 (31) a finding on pressure; 10 (9) nothing on either sensor |
| decouple_late | 37 (40) | 37/37 (40/40) | 0 (0) | a finding on pressure in every file |
| lag_8 | 10 (12) | 10/10 (11/12) | 0 (0) | nothing on either sensor, except 1 file in the second seed |
| lag_20 | 37 (37) | 36/37 (36/37) | 0 (0) | nothing on either sensor in 36 of 37 |
| noise_pressure | 40 (40) | 40/40 (40/40) | 0 (0) | 27 (25) noise supported on pressure; the rest a finding on pressure |
| noise_temp | 40 (40) | 40/40 (40/40) | 0 (0) | a finding on temp; noise supported in 1 file (0) |
| unit_pressure | 27 (31) | 27/27 (31/31) | 0 (0) | unit change supported on pressure in every file |
| **all** | **231 (240)** | **220/231 = 95% [92–97] (229/240 = 95% [92–97])** | **0/231 (0/240)** | |

## What it shows

- **The page never blamed the wrong sensor** in 471 scored files, and it never named a fault mechanism for a decoupling
  or a clock shift.
- **It points to the changed sensor in 95% of the files.** It names the right sensor for single-sensor faults and for
  the late decoupling. For clock shifts it says that neither sensor has a finding.
- **Most misses are a whole-file decoupling:** 10 of 11, and 9 of 11 in the second seed. These files have no finding on
  pressure, so the page says "nothing on either sensor". That is not wrong, but it does not point to pressure. The other
  misses are clock shifts where a change point marked one of the two sensors.
- **Extra noise on temp** is marked by a change point but is rarely supported as a noise increase. A seasonal wave
  widens temp's own spread, so the spread probe does not read it as noise.

## Limits

- Generated data, one related pair, fault kinds chosen by the authors.
- A stuck sensor gives no relation finding at all. A constant stretch has no correlation, so its windows are not
  counted. The stuck sensor is still found by the single-sensor checks.
- The attribution does not use A21's lag search. A clock shift is described as "nothing on either sensor", not as a
  lag. The lag is shown in its own box when the agents have run.
- The answer describes evidence; it does not determine a cause.
