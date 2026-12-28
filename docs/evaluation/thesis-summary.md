# Results in one page (for the thesis)

**In three sentences.**
1. The core of AegisFlow is rule-based: fixed checks compare a new sensor file with a reference and with itself, and
   fixed probes test which candidate explanations the measurements support.
2. Artificial intelligence only advises: a local model (`qwen3:4b`) adds a suggestion that the Judge checks, and the
   result is the same without it (see the [demo](../demo.md), section "Model kapalıyken").
3. On the one real dataset with fault labels (SKAB, a water loop) the page shows a problem in 25 of 33 fault windows and in 8
   of 33 healthy ones ([moving-process.md](moving-process.md)); before 2026-12-28 it was 32 and 18. On the other real data (UCI) there are no labels, so only planted faults
   were measured.

This page uses only measured numbers. Sections 1–3 were last re-measured on 2026-12-05, after the level-shift
persistence rule (a level shift must also move the level); section 5 lists what that rule changed. Each section names the
report or tool that produced its numbers, and every result can be re-run. Numbers in square brackets are 95 % Wilson
intervals.

## 1. Synthetic data: false alarms

| Measurement | Result | Source |
| --- | --- | --- |
| 30 generated healthy file pairs, normal (default) | 0 / 30 with any finding | page logic (`sensor.js`) through the workbench API |
| Same, sensitive | 2 / 30 with any finding; 0 / 30 with a problem (both were changes to review) | same |
| Same, loose | 0 / 30 | same |
| Spike checks on clean generated series, all splits | 1 false flag in 54,000 values (0.0019 % [0–0.01]) | [profiling.md](profiling.md) (the test suite checks it against the code) |
| Reference comparison, held-out clean variants | 0 / 36 cases with an unexpected finding (4 variants × 9 groups) | [baseline.md](baseline.md) (same) |

## 2. Faults planted in real data: how many were found

Data: UCI Air Quality, one year of hourly readings from a road-side multisensor device. The faults were planted into the
real data, so their place is known. There are 26 pairs of consecutive two-week windows; in 20 of them a column was fit
to plant on. Tool: [`tools/real_data_fault_trial.cjs`](../../tools/real_data_fault_trial.cjs). The method is in the
[trial](real-data-uci-air-quality.md).

| Fault (20 planted each) | Found, normal | Of these, under "Problems" |
| --- | --- | --- |
| Spike (+10 standard deviations, 3 values) | 16 | 16 |
| Stuck sensor (24 h) | 19 | 17 |
| Calibration offset (+2 standard deviations, half the window) | 13 | 11 |
| Unit error (×10, half the window) | 19 | 17 |
| Dropout (48 h empty) | 16 | 16 |
| Duplicate rows (5) | 20 | 20 |
| **All** | **103 / 120** | **97** |

- **Other sensitivities.** Sensitive found 104 / 120 (99 under "Problems") and loose 106 / 120 (100).
- **Measured again on 2026-12-28** after the small-gap rule. Before it, 19 dropouts and 106 / 120 in all were found (100
  under "Problems"): three dropouts are on columns whose own gaps are now reported without them.
- **Measured again on 2026-12-22** after the spread-probe change (section 5b). Before it, offsets under "Problems"
  were 4 and all were 93 (sensitive 95, loose 96).
- **Counting rule.** A fault is found only when a new check appears on the planted column, compared with the same
  window unmodified. These counts are therefore a lower bound.
- **Where the rest appear.** The other 6 found faults are under the folded "Changes to review".

**Rule for spikes and level shifts.**
- A spike or level shift whose largest jump exceeds the reference column's whole observed range (max − min) is a
  problem.
- On unmodified pairs the ratio was at most 0.94 for the 89 spike groups; of the 70 level-shift groups, one measured
  1.16 and all others at most 1.
- Planted spikes found were at least 1.12, and the jumps of planted unit errors at least 2.97.
- The threshold is therefore 1. Before this rule, 4 of the 16 spikes and 4 of the 18 unit errors found were under
  "Problems".

**Rule for distribution shifts** (added 2026-12-05).
- A distribution shift whose mean moved more than the reference column's whole observed range is a problem. The size
  is |new mean − reference mean| ÷ (reference max − min), the same threshold of 1 as for spikes.
- On the unmodified pairs the 132 distribution shifts measured at most 0.96. The 12 shifts of planted unit errors
  measured 1.03 to 4.21, and the 11 of planted calibration offsets at most 0.32.
- Before this rule all 12 unit-error shifts were changes to review; now none is. The counts in the table above did not
  change, because each of those unit errors already had a problem card on its column.
- The review's synthetic case (temperature about 20 °C with sd 0.5, flow about 5 with sd 1, 1000 rows) now gives
  problems, not changes: with the two columns swapped, 2 problems; with temperature halved, 1 problem.
- Source: `shift_sizes` in the output of [`tools/real_data_fault_trial.cjs`](../../tools/real_data_fault_trial.cjs);
  the synthetic case is in `apps/local/test_shift_severity_inputs.py` and `apps/local/test_sensor.cjs`.

**How large a fault must be** (fault-size curve, 2026-12-13, measured again 2026-12-22, normal; [fault-size-curve.md](fault-size-curve.md)). Each
fault kind was planted at several sizes on the same column and places in the 20 usable pairs:

| Fault | Sizes | Found | Under "Problems" |
| --- | --- | --- | --- |
| Spike | 3 / 5 / 7 / 10 sd | 13 / 14 / 16 / 16 | 2 / 9 / 15 / 16 |
| Calibration offset | 0.5 / 1 / 2 / 3 sd | 5 / 8 / 14 / 15 | 4 / 6 / 9 / 10 |
| Unit error | × 1.5 / 2 / 5 / 10 | 14 / 19 / 20 / 20 | 7 / 10 / 20 / 20 |

- Large spikes and unit errors are found and counted as problems; small ones mostly appear as changes.
- For calibration offsets the share under "Problems" now grows with the size. Before 2026-12-22 it did not (2 / 2 /
  5 / 0): the spread-ratio probe compared the whole file's spread with the reference's, and an offset over half the
  file raises that spread (about 1.80 times at 3 sd, calculated), so it read as more noise. The probe now measures the
  spread on each side of one clear change point (section 5b). A quarter of the 3 sd offsets are still not found.

**Against two simple methods** (2026-12-13, measured again 2026-12-22, normal; [baseline-methods.md](baseline-methods.md)). Same 120 planted faults,
one per-column counting rule for all methods (stricter than the trial's), and the load on the 26 unmodified pairs:

| Method | Planted faults found | Columns flagged per unmodified pair (median of 13) |
| --- | --- | --- |
| Range (outside the reference's min–max) | 10 / 120 [5–15 %] | 10 |
| Three sigma (outside reference mean ± 3 sd) | 29 / 120 [17–33 %] | 7 |
| AegisFlow, any card | 58 / 120 [40–57 %] | 10 |
| AegisFlow, problems | 90 / 120 [67–82 %] | 5 |

- The simple methods flag most columns on healthy real data, so a fault rarely adds a new flag; they find no stuck
  values, empty stretches or duplicate rows.
- Calibration offsets: three sigma 9 of 20, AegisFlow's problem group 9 (3 before 2026-12-22). The total stayed 90,
  because more columns are flagged on unmodified pairs and spikes, stuck values and unit errors lost two each.
- The load on healthy data is not precision; precision is still unknown.

## 3. Unmodified real data: how much the tool reports

These are the same 26 pairs at normal, before any fault was planted. None came out clean.

| | Median per pair | Largest |
| --- | --- | --- |
| All findings | 15 | 32 |
| Problems | 5 | 16 |
| Changes to review (folded) | 9 | 22 |

- **Effect of the spike rule.** Over the 26 pairs, problems went from 115 to 118 cards. The median stayed 3 and the
  largest went from 14 to 16.
- **Effect of the persistence rule.** Problems went from 118 to 117 cards, and the largest per pair from 16 to 15.
- **Effect of the spread-probe change (2026-12-22).** Problems went from 117 to 131 cards, the median from 3 to 5;
  changes to review went from a median of 10 to 9.
- **Effect of the small-gap rule (2026-12-27).** Problems went from 131 to 162 cards; the median stayed 5.
- **Cards by check.** Of the 404 cards:
  - distribution shift 132;
  - spikes 89;
  - level shift 70;
  - empty-rate change 79;
  - empty values 33;
  - role change 1.
- **What the problems are.** Mostly analyser outages, the dataset's `-200` gaps, and distribution shifts with a
  probe-supported mechanism.
- **What the changes are.** Largely differences between fortnights from weather and season.
- **No labels.** Without labels they cannot be split into true and false alarms.

## 3b. Which evidence layer finds which fault (synthetic, 2026-12-25)

After the small-gap rule of 2026-12-27 the union finds 238 and 239 of 240 ([small-gaps.md](small-gaps.md)). As first measured:

240 faults of 8 kinds planted in 30 fresh synthetic files, plus the 30 files unmodified
([layer-benchmark.md](layer-benchmark.md), `tools/layer_benchmark.cjs`, two seeds). Found alone: reference comparison
63% [57–69], in-file checks 42–46%, change point and drift test 63–64%; all together 223/240 = 93% [89.0–95.5] in both
seeds, with no false alarm on the 90 sensors of the unmodified files [0–4.1%]. The union beats each layer alone on the
same cases (exact McNemar p < 0.001). The 17 misses are the smallest faults: 40 empty values (10%, the reference
comparison's limit) and 1 sd drifts. Synthetic healthy files are the easy case; this says nothing about precision on
plant data.

## 4. Limits

- **The core is rule-based.** Fixed checks and fixed probes decide every finding and every "possible explanation".
  The local model only adds an advisory suggestion, which the Judge checks; with the model off the findings are the
  same (see the [demo](../demo.md), "Model kapalıyken").
- **No natural fault labels, so precision is unknown.** Detection on real data was measured only on planted faults.
  How many of the warnings on unmodified real data are real faults was not measured.
- **One real dataset.** The data comes from one device in one city over one year.
- **Small and slow shifts may appear only as changes.** A calibration offset that no probe supports and that stays
  within the reference's range is a change to review: 2 of the 13 offsets found are there (9 before 2026-12-22).
- **Slow drifts stay changes.** A synthetic temperature rising slowly by 3 °C over 1000 rows (sd 0.5) gave one change
  to review and no problem: its mean moved less than the reference's range (checked once on the analysis page,
  2026-12-05).
- **Long healthy files got more chance warnings; the threshold now grows with the length** (2026-12-13). Every value
  is its own test, so with a fixed threshold a longer file has more chances to cross it. The threshold for spikes and
  level shifts now never falls below the two-sided Bonferroni bound that keeps the chance of a false flag per column
  and check at 5 % for Gaussian noise: about 4.71 robust standard deviations at 20,000 values and 5.03 at 100,000.
  Below about 7,400 values at normal (2,300 at sensitive, and up to the row limit at loose) the sensitivity's own
  threshold is the larger one, so shorter files are judged as before. Measured on 40 seeded files of pure Gaussian
  noise (a time column and one value column), at normal:

  | Rows | Files with a spike or level shift | With the fixed threshold | Before the persistence rule |
  | --- | --- | --- | --- |
  | 1,000 | 0 / 40 | 0 / 40 | 0 / 40 |
  | 20,000 | 2 / 40 [1.4–16.5 %] | 6 / 40 | 7 / 40 (1 with a level shift) |
  | 90,000 | 3 / 40 [2.6–19.9 %] | 21 / 40 | 25 / 40 (5 with a level shift) |
  | 100,000 | 3 / 40 [2.6–19.9 %] | 22 / 40 [39.8–69.3 %] | 25 / 40 (6 with a level shift) |

  - All findings left are spikes. With independent Gaussian values the expected share is at most about 5 % per check;
    the measured 3 of 40 is within that.
  - **What it costs.** In a long file a spike must be larger to count: at 100,000 values 5.03 instead of 4.5 robust
    standard deviations. A spike of 10 standard deviations in a 50,000-value noise series is still found (unit test).
    The real-data trial uses two-week windows of 336 hourly records, below the length where the bound starts, and gave
    the same result at all three sensitivities (106, 107 and 109 of 120 found; re-run on 2026-12-13). The synthetic
    evaluations use 300 to 400 records and did not change either.
  - The tool profiles each file on its own. On the analysis page, a spike that the reference also has, about as often,
    is left uncounted.
  - Tool: [`tools/pure_noise_trial.py`](../../tools/pure_noise_trial.py). Literature: Bonferroni correction; Benjamini
    and Hochberg (1995) for a less strict alternative.
- **The reference decides the result.** On real data the tool needs a reference from comparable conditions (season,
  operating mode).
  - Against a March reference, November NOx jumps exceed March's whole range and count as problems.
  - A reference that has the same fault hides it. The page names columns where the reference has spikes.
- **Synthetic numbers are about synthetic data.** The generated series and pairs were built by the same authors as the
  checks.
- **Model advice is advisory.** The local model's comment is advisory and checked by the Judge. No root cause, model
  accuracy on real incidents or production use is claimed.

## 5. What the level-shift persistence rule changed (2026-12-05)

A level shift must now also move the level: the medians of the 5 records before and after the jump differ by at least
half the jump. It was added for a reported false level shift (a swing that came back to the same level) and was not
tuned on any evaluation.

| Measurement | Before | After |
| --- | --- | --- |
| 30 generated healthy pairs, normal / sensitive / loose | 0 / 2 / 0 with a finding | 0 / 2 / 0 |
| Real data, planted faults found, normal (under "Problems") | 104 (93) / 120 | 106 (93) / 120 |
| Real data, unmodified pairs, problems median (largest) | 3 (16) | 3 (15) |
| Simulated plant, false alarms in 20 fault-free hours (development / validation / held-out) | 5 / 6 / 1 | 1 / 3 / 0 |
| Simulated plant, noise increase on `temp_c` that opened an incident (of 20) | 18 / 17 / 15 | 16 / 16 / 14 |
| Profiling, development split, false level shifts on small-spike series | 1 / 31 | 0 / 31 |
| Pure noise, 100,000 rows: files with a level shift (of 40) | 6 | 0 |

Sources: [real-data-uci-air-quality.md](real-data-uci-air-quality.md), [plant.md](plant.md) and
[profiling.md](profiling.md). Held-out had been looked at before this rule, so its rows are not a first look.

## 5b. What the spread-probe change did (2026-12-22)

The spread-ratio probe now measures the spread inside the two parts of one clear change point, found by the change-point
estimate the project already had (`changepoint.change_point`). Without a clear split it works as before. No threshold
changed. It was made for the diagnosed offset weakness above, after those results were seen.

| Measurement | Before | After |
| --- | --- | --- |
| Real data, planted offsets under "Problems", 0.5 / 1 / 2 / 3 sd (of 20) | 2 / 2 / 5 / 0 | 4 / 6 / 9 / 10 |
| Real data, 120 planted faults, normal: found (under "Problems") | 106 (93) | 106 (100) |
| Real data, unmodified pairs: problem cards of 373, median per pair | 117, 3 | 131, 5 |
| Against simple methods: AegisFlow problems, offsets / all (of 20 / 120) | 3 / 90 | 9 / 90 |
| Simulated hypotheses, stuck sensor as the only supported mechanism (development) | 17 / 30 | 30 / 30 |
| Simulated hypotheses, unmodelled amplitude change misattributed (development) | 22 / 30 | 0 / 30 |
| Simulated plant, step-1 offset on `pressure_kpa` sole-supported (development, of 20) | 7 | 20 |
| Simulated plant, noise on `temp_c` read as an offset (development / validation, of 16) | 0 / 0 | 1 / 2 |

The gain is in offsets; the cost is more problem cards on unmodified real data, which has no labels, so whether they
are real faults is unknown. Sources: [fault-size-curve.md](fault-size-curve.md),
[real-data-uci-air-quality.md](real-data-uci-air-quality.md), [baseline-methods.md](baseline-methods.md),
[hypotheses.md](hypotheses.md) and [plant.md](plant.md).

## 6. Productisation and future work (buyer review, 2026-12-06)

A reviewer looked at the tool as a possible buyer (main `d4bb0d5`; by their account set up as the README says and tried
with more than 20 files). The verdict: not a product to buy today, but worth a free or low-cost pilot; the main risk is alarm fatigue. The five small
items it raised first (A1–A5) were fixed in the following change (status increment 95). The rest is listed here as
future work; none of it was built then. Items done later are marked *Done* with their date.

A final review of the same kind (main `371662d`) judged the tool complete as a capstone project and a candidate for a
free pilot. It raised six more small items (A1–A6: error codes in the level shift and in the flat-line advice, the
history trend across references, a "could not be compared" state, one wording for a clean result, a folded quality
page), fixed in status increment 96. Its other points were added to the lists below; again, none of them was built.

**What a buyer would change.**
- **Alarm fatigue.** None of the 26 unmodified real pairs came out clean (median 5 problems and 9 changes per pair,
  section 3). Wanted: muting a known, accepted finding for good ("normal for us"), a tolerance per sensor, and the rule
  that separates a problem from a change set per site.
- **Length-dependent chance warnings.** Pure noise gave a spike in 22 of 40 files at 100,000 rows (section 4). The
  threshold should take the file length into account. *Done 2026-12-13: 3 of 40 (section 4).*
- **Guidance on the reference.** The reference decides much of the result (section 4). In the final review, a 24-hour
  reference against a 6-hour night file gave "records missing" and changes that are only the daily cycle. Wanted: a
  warning on whether the reference's period suits the new file, an offer to compare the same time of day and duration,
  or a rolling reference (for example the last 30 days).
- **Slow drift.** In the final review a slow ramp (+3 °C over the file) appeared only as a change to review, not as a
  problem. For calibration loss this is the dangerous case; a drift check against the reference's trend is wanted.
- **Agents as presentation.** The 36 agents and the isometric agent office look like a show to a manager; the core is
  rule-based and should not be sold as artificial intelligence. Suggested: move the agent office to a technical section.
- **Unrelated code.** The repository carries much code beside the sensor tool: the order tool, the plant simulation,
  PostgreSQL, A2A and MCP (105 Python modules, 32 at the top level). None of the 24 command-line commands compares
  sensor files. Suggested: a separate package for the product.

**What a buyer would add.**
- A command such as `aegisflow compare reference.csv new.csv --json` with an exit code (0 clean, 1 problem), for
  scheduled jobs and data pipelines.
- Sources beyond files: SQL databases, InfluxDB, historians (PI, OPC UA). Folder watching is a start.
- Notifications when a problem is found: e-mail, Teams or a webhook.
- Users and roles, so it is known who decided or deleted what; today there is one local access key.
- A sensor card (unit, physical lower and upper limit, expected sampling interval) that the checks use. *Done
  2026-12-13: the sensor dictionary already held the name, unit and limits; the expected sampling interval of the time
  column was added. A file whose median step is more than 10 % away from it is a problem, even when the reference was
  sampled at the same wrong interval (status increment 100).*
- Larger inputs: 5 MB, 100,000 rows and 40 columns do not hold a day of per-second data; process large files in parts.
- A Docker package, backups, and installation and operation guides.

**Model and accuracy** (limits, not fixes; see section 4): the core is rule-based and the local model only advises, with
the same result when it is off. *Measured 2026-12-13 on the simulated agent corpus
([model-contribution.md](model-contribution.md)): the rule-based claims are the same without the model in 560 of 560
cases; the Judge kept 960 of the model's 1,040 mechanism claims as advice and rejected 80; after the calibration fix the loop
settles all 440 catalog cases alone, so the model's suggestion adds no information there (re-measured 2026-12-23). Agreement with users' decisions is not measured;* one real dataset; precision unknown (not
measured, the data has no fault labels); chance warnings no longer grow with the file's length
since the length bound (3 of 40 pure-noise files at 100,000 rows, section 4); some slow
shifts appear only as changes.

**Pilot acceptance criteria proposed by the reviewer** (not measured):
- one month on 20 of the buyer's sensors, with at least 70 % of warnings marked correct by a technician;
- at most one warning per sensor per week on healthy days;
- at least 80 % of the data faults in the maintenance records caught.

