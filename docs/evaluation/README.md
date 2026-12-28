# Evaluating the deterministic checks

For the thesis, start with the [one-page summary](thesis-summary.md) of the measured results.

`python -m aegisflow_dr.check_evaluation [--markdown] [--include-heldout]` scores the shipped checks (`diagnose_csv` and
`record_issues`) against a synthetic corpus of injected faults. `latest.md` is the committed report; a test fails if it
drifts from what the code produces.

## What is measured
- **Record level.** For every case the injector knows which `(check, column, record)` triples must be flagged and which
  look-alikes must not be (case-different identifiers, blank identifiers, valid edge amounts such as `0` or `007.10`).
  Truth comes from the injector, never from the checks under test.
- **Per check**: true/false positives, false negatives, precision and recall with explicit numerators and denominators and
  a 95% Wilson interval. A rate with no denominator is `n/a`, never 100%.
- **Error categories**: each miss is attributed to the injected pattern, each spurious finding to the variant that caused it.

## Splits and leakage
- 40 base tables ("groups") are assigned to development (60%), validation (20%) or held-out (20%) by a hash of the group id,
  so every variant of one table lives in exactly one split and every split contains every injected pattern.
- `check_leakage` reports groups, whole payloads and individual records that appear in more than one split; the corpus is
  clean and a test proves the checker detects planted leaks.
- Held-out results are produced only with `--include-heldout`. Develop and tune against development and validation; score
  held-out once, at the end. The corpus digest in the report changes if any case or label changes.

## What this does and does not show
- It is a **regression guard with measured sensitivity**: tests run deliberately broken detectors (no whitespace trim,
  case-insensitive ids, blanks as duplicates, negative amounts accepted, valid edge amounts rejected, finds nothing) and
  require the corpus to expose each one.
- 100% on this corpus is expected for simple deterministic rules whose contract the corpus was built from. It is **not**
  evidence about real data, unseen fault kinds, other schemas, or any language model. The fault kinds were chosen by the
  same authors who wrote the contract; independent, real-world labelled data would be needed to say more.

## Profiling evaluation (sensor-style series)

`python -m aegisflow_dr.profiling_eval` scores the generic profiling checks (`profiling.profile_csv`) against injected faults in
generated series: large and small spikes, flat lines, time gaps, repeated and out-of-order timestamps, null bursts and
corrupted values, plus clean series that must stay quiet. `profiling.md` is the committed report and a test fails if it drifts.
It uses the same discipline as above (hash-assigned development, validation and held-out groups, record-level truth from the
injector, Wilson intervals, `n/a` instead of 100% when nothing could be measured) and adds three things: a threshold sweep on
the development split only, a measured false-alarm rate on clean series, and column-level scoring where the finding lists too
few records to score by record. Scope: synthetic series only; nothing here is evidence about real sensors or a language model.

## Baseline comparison evaluation (current file against a stored baseline)

`python -m aegisflow_dr.baseline_eval [--include-heldout]` scores `baseline.compare` (sampling interval, volume, freshness,
empty share and a population stability index per numeric column) on generated series: 60 groups, each with three reference
batches and one current batch in 14 variants (four clean variants that must stay quiet, ten injected changes). `baseline.md`
is the committed report and a test keeps it in sync. It was generated once with held-out, after implementation and an
independent whole-branch review were complete; thresholds were fixed beforehand and not changed afterwards. The realized
split is 37 / 14 / 9 groups, so held-out intervals are wide. Per-check intervals pool correlated keys from one group and
are optimistic; case-level rates are the conservative reading. PSI is a descriptive index, not a significance test, and a
seeded no-change table shows its noise at 150, 200 and 400 values. Scope: synthetic series only; nothing here is evidence
about real sensors, other change kinds or any model.

## Hypothesis loop evaluation (simulated mechanisms)

`python -m aegisflow_dr.hypotheses_eval [--include-heldout]` runs `hypotheses.investigate` on 14 simulated scenarios per
group: eleven mechanisms from the fixed catalog, a clean batch and two changes outside the catalog (a sign flip and a
seasonal amplitude change). It uses 60 fresh groups (60 to 119), disjoint from the baseline-comparison corpus; an earlier
draft reused those groups and was corrected before held-out was scored. The split is 30 / 18 / 12 groups. `hypotheses.md`
was generated once with held-out after the whole-branch review, and a test keeps it in sync. The catalog and the injections
were written by the same authors, so modelled-scenario success measures internal consistency, not diagnosis. The two
unmodelled scenarios measure misattribution on two hand-picked changes only. A `resolved` stop does not mean correct, and
no result here is a root cause.


## Agent runtime evaluation (live local model)

`python -m aegisflow_dr.agents.agents_eval [--include-heldout]` runs the 36-role runtime on the fourteen scenarios of the
hypothesis loop evaluation, on fresh groups 120 to 159, with the local model `qwen3:4b` (temperature 0, JSON-schema
constrained, advisory and Judge-gated). `--live` records every model reply by the SHA-256 of its exact request into
`fixtures/evaluations/agents-llm-recording-v1.json`. The report always replays that recording, so CI regenerates it without
a model. The prompt (version 2), the role table and the expected specialist sets were fixed before development was scored.
The held-out split (10 groups, 140 cases) was recorded live once and scored once. `agents.md` is the committed report. It
is rendered from the per-case facts in `fixtures/evaluations/agents-cases-v1.json` (`--save-cases` / `--from-cases`). A
test keeps both in sync and replays the first case of each split to show the saved facts match the code. The report
states the model's weakness plainly: its suggestion often repeats the catalog order of the explaining mechanisms instead
of telling them apart. Agreement with an injected label on simulated cases is not diagnostic accuracy on real data.

**v2 (prompt version 3).** The v1 weakness came from A23's input: given only check names, several catalog mechanisms
explain the same observation. In v2 A23 instead reads a deterministic qualitative reading of each observation
(`aegisflow_dr.readings`) and the mechanisms' signatures in those words. The prompt was tried on v1 development groups
and frozen before v2 was recorded on fresh groups 160 to 199 (`--protocol 2`, `agents-v2.md`). Held-out, scored once:

- the model's first choice is the injected mechanism in 99/99 modelled cases, against 40/110 in v1;
- a sign flip outside the catalog is left to `genuine_change`;
- a seasonal amplitude change is still misattributed;
- on duplicate delivery the model pads its list with two wrong-direction mechanisms, which the Judge rejects;
- one remediation draft (A29) timed out.

The readings use the same aggregates and documented thresholds as the probes. The agreement therefore shows correct
mapping of documented signatures, not independent diagnosis. v1 keeps its prompts; both recordings were recorded again on 2026-12-22/23 after a deterministic calibration fix.

[What the local model adds](model-contribution.md) runs the v2 corpus twice, with the recorded model answers and with
the model unreachable: the rule-based claims are the same in all 560 cases, and after the calibration fix the loop settles every
catalog case alone, so the model adds advice (a remediation draft, a planner note) but no measured information.

[Challenge mode](challenge.md) plants a secret fault in a copy of the healthy example file and scores the analysis on
four questions. Over 120 seeded rounds the planted sensor was found in 108 (90%), with no other sensor named. The
rounds showed that mid-file unit errors were never explained (0 of 15); after the unit probe was changed, 15 of 15.
Three more fault kinds followed: 231 of 240 new rounds found, 201 with the right explanation. An offset with spikes was
explained in 0 of 25 rounds at first and in 16 of 24 new ones after the spread probe was changed.

## Measured quality page

The workbench's `/quality` page shows every evaluation above through `aegisflow_dr.quality.summary()` (`GET /api/quality`).
It reads each report's own numbers and normalises its rates to counts with a 95% Wilson interval, and it adds no
measurement of its own. Headline rates pool the cases of a split across scenarios. Cases of one group or seed share data,
so a pooled interval is optimistic, and the per-scenario tables are the conservative reading.

- [Trial on real sensor data (UCI Air Quality)](real-data-uci-air-quality.md): the first run on data not generated for this project
- [Fault-size curve on real data](fault-size-curve.md): how large a planted spike, calibration offset or unit error must be
  before it is found
- [AegisFlow against two simple methods](baseline-methods.md): a range check and a three-sigma check on the same planted
  faults and unmodified pairs
- [The second looks on real data](real-data-second-looks.md): the sensor twin, the usual level and the references' own
  variation on the same planted faults. No fault is hidden (90 to 94 of 120 found, 80 to 84 after the small-gap rule); the flags on unmodified windows fall
  only a little
- [Which evidence layer finds which fault](layer-benchmark.md): 240 planted and 30 unmodified synthetic files; the
  reference comparison, the in-file checks and the change point alone find 42–72%, together 99% (McNemar p < 0.001)
- [Small gaps, uneven clocks and the ways people write a table](small-gaps.md): columns that were silently read as text are
  read; 10 to 40 empty values of 400 are found in 600 of 600 generated files (0 before), with no healthy file flagged; the
  price on real data is stated
- [Problems and changes when the healthy process moves](moving-process.md): what the page calls a problem. On SKAB healthy
  windows with a problem fall from 18 to 8 of 33, fault windows from 32 to 25; on 390 generated faults 263 instead of 278 are
  under "Problems". On fresh files where only the process moved, problems fall from 18 to 0 of 30, and exactly the faulty sensor
  is named in 261 instead of 228 of 390
- [Labelled faults of a real test bench](real-data-skab.md): 33 runs of SKAB. Counting every card, AegisFlow flags all fault windows and all
  healthy ones too, so it does not separate them there; three sigma flags 31 of 33 and 14 of 32
- [When only the relation between two sensors changes](relations-benchmark.md): 480 generated files; the window
  relation check has no false alarm on 80 unmodified files, names where a break is, and finds 17–18 late breaks the
  whole-file rule misses; it adds no fault that all detectors together miss
- [Process rules](process-rules.md): 40 generated cooling loops; the declared rules found all 160 faults and raised
  nothing on 40 clean files; a leak that no inferred relation saw (0 of 40) was found every time. The rules were written
  by the same authors as the process, so this is a best case
- [All methods on the same files](methods.md): 840 generated files, one rule. The full system found 740 of 750 faults, the
  best of four common methods (range, three sigma, Isolation Forest, LOF) 403. It still flagged 11 of 60 clean files and 6
  of 30 process changes. A best case on generated data
- [Three second looks before a sensor is blamed](reference-variation.md): comparing the references with each other halves
  the flagged clean files (10 to 5 of 60) at the price of 5 of 744 found faults; asking the twin stops wrong correction
  proposals after a process change (12 to 0 of 100); chance relations no longer count as broken (3 to 0 of 100 clean files)
- [How much to correct](correction-size.md): the other sensors give the size of an offset. Right corrections of an offset
  rose from 1 to 52 of 100 generated files; on real data the median error fell from 17.9% to 6.4%
- [How many references are enough](reference-count.md): with one reference 64 of 100 healthy files are flagged, with five 22
- [Sensors that go silent together](shared-outages.md): one outage is shown as one event. On 26 unmodified real windows
  the problems to read fall from 162 to 95; none of 165 planted single failures was put into a shared outage
- [Context profiles](context-profiles.md): 800 generated files. With a daily cycle the fixed layers found 8 of 40 offsets
  of one standard deviation, the profile per hour 36. On 280 healthy files the fixed layers named a sensor in 39, the
  profile in 2. A best case on generated data
- [Sensor twin](sensor-twin.md): 40 generated machines; the faulty sensor was singled out in all 240 files in which it has
  a twin, no healthy one was blamed, and none of 80 process changes was taken for a fault. Its what-if answer is wrong
  when one sensor is moved by hand (0 of 80), and its interval is too narrow (59 of 80). A best case on generated data
- [Where a slow trend is heading](trend-forecast.md): no projection without a trend or after a single step (0 of 200
  each); in the drift settings 221 of 228 "reaches the limit" statements came true within 5 files; a drift that has
  just started is announced beforehand in only 30% of the moments; a random walk is taken for a trend in 6%
- [Updating the reference after a real process change](reference-update.md): after a step change, one saved "new
  operating point" brought the false alarms in files 3–9 from 280 to 41 (40 of them the first report); during a slow
  drift no update helped (266–278 of 280); all test faults were still found; a wrongly judged unit error or stuck
  sensor was always blocked, a 1.5 standard deviation offset only in 12 of 840
- [Earlier cases like this one](cases.md): 520 searched files; the earlier analysis shown first had the same
  scenario in all of them, with one verdict in five reversed the verdict most matches carry was still right in all
  520 (the three shown examples in 79.5%), and with renamed sensor columns only file-level findings matched (200/520)
- [Without which records would the distribution check pass?](counterfactual.md): 452 scored files over two group
  sets; the check on parts of the file gave the expected answer in 451, with the split within 10 records of the true
  start, and no note on a sensor that was not changed
- [Is a broken relation put down to the right sensor?](relation-attribution.md): 471 scored files over two seeds; the
  evidence names exactly the changed sensor in 95%, and no file blames a sensor that was not changed
- [When two or three faults act at once](multi-fault.md): 2,640 generated cases per set of groups. Two faults on two
  sensors are both explained in 899–900 of 900 cases, and no wrong mechanism is supported anywhere. Offset and noise
  on one sensor end with nothing supported. Three faults need more than the default 6 probes. The challenge mode with
  two secret faults finds 91–94% of 240 faults, about the same as with one fault

Since 2026-12-05 the page opens with the real-data trial: planted faults found at normal sensitivity, how many of the
26 unmodified pairs came out clean (none), and precision shown as unknown. These numbers are read from
[`real-data-uci-air-quality.md`](real-data-uci-air-quality.md); if that report is missing or its sentences no longer
match, the panel is left out rather than showing old numbers. The simulated and synthetic sections follow, folded. The
CSV-check section is labelled as order-file checks, not part of the sensor analysis.
