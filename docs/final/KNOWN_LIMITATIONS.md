# Known limitations

What the system does not do, or does not do well, as measured or as built. Numbers come from
`docs/final/EXPERIMENTAL_EVALUATION.md` unless a line says otherwise.

## Data

- **A healthy process that drifts is still flagged now and then** (`docs/evaluation/moving-process.md`). On SKAB, the only
  labelled real data, the page shows a problem in 25 of 33 fault windows and in 8 of 33 healthy ones with five references, and in
  32 of 33 and 20 of 32 when a run is its own reference. Counting changes to review too, every window is flagged. Its faults are
  faults of the process, not of a sensor.
- **Usual variation needs three references.** With fewer, a shift within the usual variation stays under "Problems". With three
  or more, a small real fault can land under "Changes to review" (15 of 390 generated faults, 14 of 390 on fresh ones).
- **"No longer fit together" names no sensor.** When related sensors part and the data cannot tell which one changed, the page
  shows one change to review for the group. 20 of 74 such small faults still stay silent.
- **No plant data.** The other real data, the public UCI Air Quality set, has no fault labels: on it we report how often
  each method fires and whether planted offsets are found, never precision.
- **How a table is written** (`docs/evaluation/small-gaps.md`). Dates, long or scientific numbers and marks such as NaN are
  read and listed on the page. A column with a unit in its cells (`23.4 C`) and a time of day without a date are not; the page
  names the first. When day and month could be either, the reading is a guess and is shown.
- **The second looks bring little relief on real data.** On unmodified UCI windows the sensor twin, the usual level and
  the references' own variation took the problem flags from 121 to 118 with one reference file and from 90 to 79 with
  three. No window becomes clean, and the twin names the faulty sensor in only 10 of 100 planted faults
  ([real-data-second-looks.md](../evaluation/real-data-second-looks.md)).
- **Shared outages** (`docs/evaluation/shared-outages.md`) are recognised from 5 empty records on, when the sensors stop
  and return together. Sensors that stop one after another stay separate problems. The card does not say what stopped.
- **Internship-company data** is not used. It needs the company's permission and a separate approval.

## Detection

- **Irregular time stamps** are found from 5 uneven steps on, each at least 40% off the usual step. Smaller jitter is not
  reported.
- **Small offsets in noisy, cyclic data** are often not located: a change point needs a clear statistic (30) and at least
  10 records on each side. In the first held-out run the offsets that were not located, or located far off, were mostly
  the smallest sizes at the highest noise, and noise 2 hiding the cycle.
- **Period mismatch.** When the new file's cycle period differs from the references' by more than 10%, the change point
  evidence is marked "uncertain" and nothing is corrected automatically. A segment must span at least 3 periods for the
  period to be checked at all.
- **Lag between sensors (A21).** Searched within ±12 records on the first 4,000 records of each file, only for pairs with
  |r| ≥ 0.5 in the references and only when the reference files agree on the lag. A lag of one record is not reported. A lag says the sensors are out of step; it does not
  say which one is wrong or that one causes the other.
- **Relations in windows (`aegisflow_dr.relations`).** A relation is watched only when it is stable in the references
  (|r| ≥ 0.5 in at least 80% of the 60-record windows). Its break is named to the window: in the benchmark a late break
  was named a median 14 records early and at worst 148 records late (`docs/evaluation/relations-benchmark.md`). On long
  files, the windows keep the references' size and are spread out, so a short break between two windows can be missed.
  The check adds no fault that the other detectors together miss; it adds the interval. A clock shift of 3 records is
  not found by any detector at wave periods of 60–140 records.
- **Several faults at once** (`docs/evaluation/multi-fault.md`):
  - Faults on different sensors are explained one by one, as well as a single fault.
  - Offset plus extra noise on one sensor refutes both candidates. The record then supports nothing ("No candidate
    supported").
  - Stuck values plus scattered empty values on one sensor: the empty values are rarely explained (3–6 of 60).
  - Three faults, one per sensor, are all explained in 71% of cases with the default budget of 6 probes, and 100% with
    20. The budget was not changed. The page says when the budget is used up.
- **Which records a distribution shift comes from** (`docs/evaluation/counterfactual.md`). The card applies the same
  check to the parts of the file before and after the sensor's strongest change point. Only one split per sensor is
  used, and both parts need 150 values, so a change in the first or last 150 records cannot be checked this way. The
  note says what the check finds without some records, not what the sensor should have measured. It is not kept in a
  saved analysis.
- **Where a trend is heading** (`docs/evaluation/trend-forecast.md`). A straight line through the last analyses, counted
  in analyses, not days. It is not a failure date or a remaining-useful-life estimate. It is late for a drift that has
  just started (30% of the moments announced beforehand), a random walk is taken for a trend in 6% of the moments, and files analysed out
  of order give a wrong trend. Measured on generated series only.
- **Updating the reference** (`docs/evaluation/reference-update.md`). A new reference set is proposed only after a
  person marks a result a false alarm, and it is saved only by the person, under a new name. It helps after a step
  change and not during a slow drift. It cannot tell a small offset fault from a process change: a wrongly judged
  1.5 standard deviation offset passed the checks in 828 of 840 cases.
- **Earlier cases like this one** (`docs/evaluation/cases.md`). The card finds earlier analyses with a person's verdict
  whose findings overlap the new ones, sensor by sensor. It needs the same column names: with renamed columns only
  findings on the whole file matched (200 of 520 queries). It does not weigh how large a shift was. With one verdict in
  five reversed, the three examples shown were right in 79.5% of cases, so the card gives the count of all verdicts
  first. Analyses saved before this change have no signature and are never matched. A verdict is shown, never applied.
- **Why a relation broke** (`docs/evaluation/relation-attribution.md`). The page links a broken relation to what the
  single-sensor checks say about its two sensors. In the measurement it named exactly the changed sensor in 95% of the
  files, and it named no wrong one. In a decoupling over the whole file, pressure often has no finding of its own, so the
  page says only that neither sensor has one. A stuck sensor gives no relation finding, because a constant stretch has
  no correlation. A clock shift is not called a lag here; the lag search reports it in its own box.
- **Declared rules** in the sensor dictionary are a person's statement. They are checked as written. When the
  references break a rule too, the page says the rule may need review; it never changes the rule or the file. A broken
  rule that the references keep counts as a problem. The measurement (`docs/evaluation/process-rules.md`) uses generated
  data and rules written by the authors, so it is a best case. The agents do not read the
  declared rules; only the page's fixed checks do.
- **Sensor twin and what-if** (`docs/evaluation/sensor-twin.md`). This is a data twin of the sensors, not a digital twin of
  a plant. It needs sensors that go together in the references, and at least three of them to say which one is wrong. The
  what-if answer is what the references showed at that level: it was wrong in all 80 cases where one sensor was moved by
  hand. Its interval covers the slope only and held the real level in 59 of 80 answers. Generated data only.
- **Comparison with common methods** (`docs/evaluation/methods.md`). Generated files with faults by the same authors. When
  the healthy process wanders, the full system flagged 11 of 30 clean files. It named exactly the faulty sensor in 75% of
  the fault files. An analysis takes about 0.6 s for 400 records, the simple methods a few milliseconds.
- **Few references** (`docs/evaluation/reference-count.md`). With one reference file 64 of 100 healthy generated files were
  flagged, with five 22. The page says so when findings rest on fewer than three.
- **Usual variation, corrections and chance relations** (`docs/evaluation/reference-variation.md`). The sentence "this may be
  usual variation" needs three reference files and stood on a faulty sensor in 7 of 750 files. It never removes a finding.
  If two of three related sensors fail alike, the twin reads it as a process change. Generated data only.
- **Context profiles** (`docs/evaluation/context-profiles.md`). Measured on generated files only. A yearly pattern needs
  references from several years and was not measured. An operating mode needs its own column. The profile does not
  change the verdict of the fixed checks; it only stands beside it.
- **CUSUM** is not used (decided by the project owner); drift is measured with a Theil-Sen slope.

- **Very small empty stretches.** Fewer than 10 empty values, or a rise of 2 percentage points or less, are not flagged. The
  rule brings more warnings on real data with natural gaps (UCI: 162 problem cards instead of 131, 95 instead of 90 with shared
  outages put together), and planted faults on such columns count as missed (80 instead of 90 of 120).

## Correction

- A30 corrects only two mechanisms: a calibration offset (subtract a value) and a unit change by a power of ten (divide).
  Drift, stuck values, dropouts, gaps and spikes are never corrected automatically.
- An offset is corrected only when its change point is strong and both sides are flat, or when every quarter of the file
  shows the same shift. The first held-out run (v1) corrected drifts as offsets; the rule was tightened and the final
  numbers come from new unseen sets (held_out_2, period_mismatch_2). The v1 failures are reported, not hidden.
- **On real data a proposal can still be far off.** On UCI windows with a planted 2 sd offset, 57 of 66 proposals were
  within 25% of the planted size (median error 6.4%, largest 91%). The 43 that the sensor twin sized were all within 25%;
  the 23 others were off by a median 18% (`docs/evaluation/correction-size.md`). Real air data has level changes of its own. A proposal must be checked by a person; the copy's report gives the numbers.
- **A unit change that starts inside the file** is now explained and corrected from the step on (18 of 18 synthetic
  cases on held_out_2 after the change, but that set had been seen before; 14 of 14 in a challenge trial with a new
  seed). It is measured only on synthetic ×10 steps; real data with a unit change inside a file was not tried.
- The corrected copy is made only from a finished run and only for the very file that run analysed (checked by SHA-256).
  The correction is applied to the copy; the person must still decide whether the copy is right.
- **An offset with spikes on the same sensor** is found every time, but a small one is often not explained: with 1 sd,
  3 of 9 new challenge rounds; with 2 or 3 sd, 13 of 15 (synthetic, [challenge.md](../evaluation/challenge.md)).

## History

- The sensor health table and the slow-drift rule need each sensor's distance from the reference (`shift`). Analyses
  saved before increment 105 do not have it, so they show their state but cannot take part in the slow-drift rule.
- Means made against different references are not compared: the table uses the references used most often.
- **Sensor state** (healthy, degrading, quarantine advised, recovering) follows fixed rules over the saved analyses in
  that table only. "Quarantine advised" is advice; no value is held back, changed or filled in, and the rules were not
  measured against labelled sensor histories.
- **The sealed record book** (`apps/local/ledger_store.py`) has no secret key and no outside time stamp. It shows an
  analysis changed by hand after it was sealed, and an entry changed or taken out of the chain, but someone who can
  write the state folder can rewrite the whole chain consistently. Only a last seal written down or printed earlier
  shows that. Analyses saved before the book existed are sealed when it is first opened, not when they were saved.

## Agents and model

- The 3 model roles and the 2 hybrid roles use a small local model (Ollama `qwen3:4b`). Its text is advice: the Judge
  (A27) rejects any claim that does not cite stored evidence. Without the model, A23 and A29 report "needs evidence".
- The recorded agent runs used by `tests/test_agents_eval.py` must be recorded again with the model after engine changes
  (about 2.5 hours); until then those replay tests fail and are listed as such.

## Product

- Large files take time: 11 s for a week of minute readings from nine sensors with three references, 59 s and 1.6 GB of
  memory for the largest allowed files (five references of 5 MB and 40 columns). The goal of 30 s is not met there.
- Folder watching works only while the page is open.
- Saved references are stored as base64 text with owner-only file permissions; they are not encrypted.
- Uploaded files get no freshness check (the check-time field was removed on 2026-12-20).
