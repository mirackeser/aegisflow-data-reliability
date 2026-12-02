# Sensor Data Consistency Analysis Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (recommended here) or superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One page where a person gives a reference sensor CSV and a new one, sees the inconsistencies, the candidate explanations, the local model's advisory comment, and saves a PDF.

**Architecture:** A new page `/analyze` (`apps/local/sensor.js`: a pure core followed by browser code, the pattern of `report.js`) on the existing endpoints `/api/profile`, `/api/baselines/save|compare|investigate` and `/api/agents/run`. No engine change. Committed synthetic example files served as static assets.

**Tech Stack:** Python 3.11+ standard library, vanilla JavaScript, `node:assert` tests, local Ollama `qwen3:4b` (optional at run time).

**Spec:** `docs/superpowers/specs/2026-12-02-sensor-analysis-design.md`

## State at hand-over (2026-12-02)

Branch `feat/sensor-analysis` holds the spec and this plan. Checked by running the code: with one reference file from
`hypotheses_eval.scenario(1000, name)` (first reference only) and `as_of` `2026-01-02T02:40:00`, the five examples below
give the expected result; the agent run on the unit-error file completes in about 10 s with A23 suggesting
`unit_change` (Judge verdict `advisory`); on the healthy file A23 is not selected.

## Global Constraints

- USD 0. No new dependency, no model download, no engine change under `src/aegisflow_dr`.
- Code, docs, commits, PR in English; UI in Turkish and English via `strings.js`, key prefix `sa.`.
- CSP `style-src 'self'`: no inline `style` attributes; file content is rendered with `textContent` only.
- Limits: 1 to 5 reference files; each file 1 to 1,000,000 bytes; 20,000 rows; 40 columns.
- Never claim a root cause. The model comment is labelled advisory. Examples are labelled synthetic.
- Nothing is deleted: the other pages stay reachable under "Advanced".
- CI green with 100% branch coverage; never merge with a failed or pending check.
- Serve with the preview server on `127.0.0.1` (`localhost` returns 403). The access token is never committed.

## Review Focus

1. A file that is not a valid CSV or is over a limit: the reason is shown and no earlier result stays on screen.
2. Checks that could not run (short reference, no "as of"): the verdict never says plain "consistent"; it says
   consistent in the checks that ran and lists the others.
3. A new file with different columns: added and missing columns appear as findings.
4. Model not running, run busy or run failed: the findings stay; only the comment area reports it.
5. Files or language changed while a run is in progress: a late answer for older files is discarded.

## Files

| File | Responsibility |
|---|---|
| `tools/build_sensor_examples.py` (new) | `build() -> dict[str, bytes]`; run as a script, writes the files |
| `apps/local/examples/*.csv` (new) | Committed synthetic examples |
| `apps/local/sensor.js` (new) | Pure core and the `/analyze` page |
| `apps/local/test_sensor_examples.py`, `test_sensor.cjs` (new) | Tests |
| `workbench.py`, `index.html`, `app.js`, `strings.js`, `style.css`, `test_workbench.py`, `test_strings.cjs`, `.github/workflows/check.yml` | Wiring |

---

### Task 1: Example files

**Interfaces — produces:** `/examples/reference.csv`, `unit_error.csv`, `calibration_offset.csv`, `missing_values.csv`,
`missing_rows.csv`, `healthy.csv` (public assets, `text/csv`). `GROUP = 1000`, `AS_OF = "2026-01-02T02:40:00"`.

- [ ] **Step 1: Failing test** `apps/local/test_sensor_examples.py` (put `tools/` on `sys.path`):

```python
EXPECTED = {  # file: (supported (mechanism, column) or None, records)
    "unit_error.csv": (("unit_change", "pressure_kpa"), 400),
    "calibration_offset.csv": (("calibration_offset", "temp_c"), 400),
    "missing_values.csv": (("field_outage", "flow_lpm"), 400),
    "missing_rows.csv": (("partial_load", None), 160),
    "healthy.csv": (None, 400),
}
def test_committed_files_match_the_generator(self):
    for name, data in build_sensor_examples.build().items():
        self.assertEqual((EXAMPLES / name).read_bytes(), data)
def test_each_example_shows_its_expected_result(self):
    base = build_baseline([(EXAMPLES / "reference.csv").read_bytes()])
    for name, (truth, records) in EXPECTED.items():
        payload = (EXAMPLES / name).read_bytes()
        record = investigate(base, payload, as_of=build_sensor_examples.AS_OF)
        supported = [(h["mechanism"], h["column"]) for h in record["hypotheses"] if h["status"] == "supported"]
        self.assertEqual(supported, [truth] if truth else [])
        self.assertEqual(compare(base, payload, as_of=build_sensor_examples.AS_OF)["records"], records)
        self.assertEqual(bool(record["observations"]), truth is not None)
```

and in `apps/local/test_workbench.py` an HTTP test: `GET /examples/reference.csv` is 200 `text/csv`;
`GET /examples/../workbench.py` is not 200; `GET /analyze` is 200 HTML.

- [ ] **Step 2:** `PYTHONPATH=src python -m unittest discover -s apps/local` → the new tests fail.
- [ ] **Step 3:** Write the generator (`hypotheses_eval.scenario(GROUP, name)`; scenario names `unit_change`,
  `calibration_offset`, `field_outage`, `partial_load`, `clean`; `reference.csv` is `references[0]`), run it, add the
  six paths to the fixed asset map and `/analyze` to `pages` in `workbench.py` (no directory serving).
- [ ] **Step 4:** Same command passes.
- [ ] **Step 5:** Commit `feat: synthetic sensor example files`.

### Task 2: Pure core

**Interfaces — produces** (exported from `sensor.js` when `module` is defined):

- `SA_BASELINE='sensor-analysis'`, `SA_MAX_REFS=5`, `SA_MAX_BYTES=1000000`, `SA_AS_OF='2026-01-02T02:40:00'`
- `SA_EXAMPLES`: `[{key,file}]` with keys `unit`, `offset`, `values`, `rows`, `healthy` → the Task 1 files
- `saProblem(refs, current) -> null | 'sa.err.noref' | 'sa.err.count' | 'sa.err.nofile' | 'sa.err.size'`
  (checked in that order; size means empty or over `SA_MAX_BYTES`, any file)
- `saModel(comparison, record) -> {state, count, records, asOf, sha, baselineDigest, findings, skipped}`;
  `state` is `'inconsistent'` when `record.observations` is non-empty, else `'consistent_partial'` when
  `comparison.not_evaluated` is non-empty, else `'consistent'`. `findings[i] = {observation, finding, supported, open}`:
  `finding` is the comparison finding for a `source:'baseline'` observation (same order as `comparison.findings`) and
  `null` for a profile one; `supported` are hypotheses with status `supported` whose `explains` has the observation id;
  `open` counts those with status `open`.
- `saComment(detail) -> {state, mechanisms, verdict, agreed, modelOnly, code, runId}`; `state` is `running`
  (detail.state `running`), `error` (detail.state `error`), `not_asked` (A23 absent or skipped), `unavailable`
  (A23 ran without a suggestion; `code` is its error code) or `done`. Take the model block from
  `incCandidates(detail.record, null).model` (`incident.js`; reach it under node the way `report.js` does).

- [ ] **Step 1: Failing tests** `apps/local/test_sensor.cjs`, with small literal fixtures:

```js
assert.equal(S.saProblem([],{size:10}),'sa.err.noref');
assert.equal(S.saProblem(Array(6).fill({size:10}),{size:10}),'sa.err.count');
assert.equal(S.saProblem([{size:10}],null),'sa.err.nofile');
assert.equal(S.saProblem([{size:10}],{size:1000001}),'sa.err.size');
assert.equal(S.saProblem([{size:0}],{size:10}),'sa.err.size');
assert.equal(S.saProblem([{size:10}],{size:1000000}),null);
assert.equal(S.saModel(cmp([],[]),rec([],[])).state,'consistent');
assert.equal(S.saModel(cmp([],[{check:'freshness',column:'ts',reason:'no_as_of'}]),rec([],[])).state,'consistent_partial');
const m=S.saModel(cmp([shift],[]),rec([obsShift,obsFlat],[supportedUnit,openGenuine,refutedNoise]));
assert.deepEqual([m.state,m.count],['inconsistent',2]);
assert.deepEqual(m.findings[0].finding,shift);assert.equal(m.findings[1].finding,null);
assert.deepEqual(m.findings[0].supported.map(h=>h.mechanism),['unit_change']);assert.equal(m.findings[0].open,1);
assert.equal(S.saComment({state:'running',record:null,run_id:'r'}).state,'running');
assert.equal(S.saComment({state:'error',record:null,run_id:'r'}).state,'error');
assert.equal(S.saComment(done([])).state,'not_asked');
assert.deepEqual([S.saComment(done([a23Failed('MODEL_UNAVAILABLE')])).state,S.saComment(done([a23Failed('MODEL_UNAVAILABLE')])).code],['unavailable','MODEL_UNAVAILABLE']);
assert.deepEqual(S.saComment(done([a23Suggests(['unit_change'])],advisory)).mechanisms,['unit_change']);
assert.equal(S.saComment(done([a23Suggests(['unit_change'])],advisory)).verdict,'advisory');
```

- [ ] **Step 2:** `node apps/local/test_sensor.cjs` fails (module missing).
- [ ] **Step 3:** Implement the core.
- [ ] **Step 4:** Passes. Add the command to the CI node step.
- [ ] **Step 5:** Commit `feat: sensor analysis core`.

### Task 3: The page, with deterministic results

**Interfaces — consumes** Task 2, and the globals `h`, `t`, `request`, `requireSession`, `JSON_HEADERS`, `blBase64`,
`blDetail`, `hyCard`, `blReason`, and
`profilePanel` (give it an optional result argument; its existing caller stays as it is). **Produces** `renderSensor()`, `saBrief() -> {happened, next}`, `saReset()`.

Page order: files (reference input, new-file input, optional "as of" `datetime-local`, button "Analyse"; example
buttons that fetch the assets and run at once with `SA_AS_OF`), file summary (the profile of the new file from
`POST /api/profile`, body the raw bytes, `Content-Type: text/csv`), verdict banner, one block per finding (check name,
column, `blDetail` sentence or the profile check name, then `hyCard` for each supported candidate, or the sentence
"No catalog explanation is supported"; show `hy.genuine` when `genuine_change` is open), checks that did not run with
`blReason`, and the limits note (measured quality figures describe simulated scenarios, not these files; distribution
checks need 150 values).

Run: `saProblem` → `save` `{name:SA_BASELINE, references_b64, replace:true}` → `compare` and `investigate` with the same
body `{name, csv_b64, as_of?}`. A sequence number is bumped on every file change and run; an answer with an old number is
dropped. Discard the investigation if `hyMatches(record, comparison)` is false. On error clear the result and show the
server message.

Wiring: `'/analyze':'analyze'` in `PAGES`; unknown paths and `/` go to `/analyze`; brand link too. Navigation:
"Analysis" (`nav-primary`) and "Measured quality" visible, the rest inside `<details class="nav-more">` "Advanced",
closed on navigation. Set `document.body.dataset.screen`; on `analyze` hide the order-data sidebar and use the full
width. Add the screen section, script tag, asset entry, strings (`page.analyze.*`, `brief.analyze.*`, `sa.*`), footer
text, and `sensor.js` to the source list in `test_strings.cjs`.

- [ ] **Step 1:** Add to `test_sensor.cjs`: `saBrief` returns the connect sentence when not connected, and a different
  "what happened" for no result, consistent, and inconsistent with the count.
- [ ] **Step 2:** Fails.
- [ ] **Step 3:** Implement page and wiring.
- [ ] **Step 4:** All node tests and `PYTHONPATH=src python -m unittest discover -s apps/local` pass.
- [ ] **Step 5:** Browser: each of the five examples (TR and EN, desktop and 375 px); a non-CSV file shows the reason
  with no old result; a new file lacking a column shows it as a finding; running without "as of" on the healthy file
  shows the partial verdict; keyboard only works; console has no errors.
- [ ] **Step 6:** Commit `feat: sensor analysis page`.

### Task 4: The advisory model comment

**Interfaces — consumes** `saComment`. After the findings render, `POST /api/agents/run`
`{csv_b64, baseline:SA_BASELINE, as_of?, name}`, then `GET /api/agents/runs/<run_id>` every 1000 ms while `running`, at
most 120 times. Only for `state==='inconsistent'`; otherwise show "the model was not asked".

Area content: heading "AI comment (advisory)"; suggested mechanisms in order (`hy.mech.*`), the Judge verdict, which of
them the probes support (`agreed`) and which only the model suggests (`modelOnly`), and a link to `/flow?run=<run_id>`.
Distinct sentences for busy (409), unavailable (with `code`), error and timeout; each leaves the findings in place.

- [ ] **Step 1:** Test in `test_sensor.cjs` a pure `saCommentKey(comment) -> string` mapping the states
  `running|done|not_asked|unavailable|error|busy|timeout` to `sa.ai.<state>`; add those strings.
- [ ] **Step 2:** Fails. **Step 3:** Implement. **Step 4:** Passes.
- [ ] **Step 5:** Browser with Ollama running: unit-error example shows `unit_change`, advisory. Change the files while
  it runs: the old comment never appears. With the model stopped or unreachable if that can be done without touching the
  user's Ollama, else by the unit test only; say which.
- [ ] **Step 6:** Commit `feat: advisory AI comment on the analysis`.

### Task 5: PDF, documents, hand-over

- [ ] **Step 1:** "Save as PDF" button (`window.print()`), shown when a result exists. The print view
  (`@media print`, scoped to `body[data-screen="analyze"]`) shows: title, generated time, file names, new-file SHA-256,
  baseline digest, record count, verdict, findings with candidates, the comment, skipped checks, limits. No navigation,
  inputs or buttons. The identifiers come from
  `saModel` (`sha`, `baselineDigest`). Verify the print output in the browser.
- [ ] **Step 2:** README: new title "AegisFlow — AI-assisted sensor data consistency analysis" and a short lead with the
  goal and four objectives from the spec; the pages table in `apps/local/README.md`; increment 71 in
  `docs/delivery/status.md`.
- [ ] **Step 3:** Presentation outline in Turkish at `work/sunum-taslagi.md` (git-ignored): problem, goal, objectives,
  method, demo steps with the five examples, measured results copied from the committed reports with their split and
  counts, limits, next steps. Send it to the user.
- [ ] **Step 4:** Full tests, `python tools/check_repository_hygiene.py` as CI runs it, `/code-review` of the branch,
  fix real findings.
- [ ] **Step 5:** Commit, push, open the PR, wait for all checks green, merge (pre-approved by the project owner).
