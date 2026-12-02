# Design: a narrowed product, "AI-assisted sensor data consistency analysis"

Turkish title for the presentation: **Yapay Zekâ Destekli Sensör Verisi Tutarlılık Analizi**.

## Intent

The project is too broad to present. It is narrowed to one story that can be shown in a few minutes: a person gives a
known-good sensor file and a new one, and sees what is inconsistent, what could explain it, and a report. The work has
to be finished quickly so that presentations can start.

**Goal.** Notice faulty sensor data before it reaches a report or a decision.

**Objectives.**
1. Upload CSV files and profile them.
2. Find inconsistencies against the reference (missing values, shifted values, unit errors, missing rows, late data).
3. Show candidate explanations for each finding, with the measurements behind them.
4. Produce a PDF report of the result.

**Presentation content.** Problem, method, live demo, measured results, limits.

## What already exists

The engine and the endpoints are there: `/api/baselines/save`, `/compare`, `/investigate` and `/api/agents/run`
(which accepts a saved baseline and uses the local model). On 2026-12-02 four synthetic scenarios (unit change,
calibration offset, field outage, partial load) were run through the engine with one reference file of 400 rows: each
produced one observation and supported only the injected mechanism. The new work is the interface, the examples and
the report. No engine change is planned.

## Approaches

| Approach | Trade-off |
|---|---|
| **A new focused page on the existing endpoints (picked)** | Least new code; the old pages stay as they are |
| Rework the Data sources page | It also carries the order-CSV workflow, so changes there are riskier |
| A separate small application | Rewrites code that already works and is tested |

The topic (sensor analysis rather than a new document-matching project) was chosen by the project owner.

## Design

**One page, `/analyze`, shown first after the access token.**

1. **Files.** One or more reference CSVs and one new CSV, or one click on an example: unit error, calibration offset,
   missing values, missing rows, healthy file. Examples are committed synthetic files and are labelled as synthetic.
2. **Verdict.** "Consistent with the reference" or "N inconsistencies found".
3. **Findings.** Each as a plain sentence with its numbers, then the candidate explanations the fixed probes support.
   "No catalog explanation is supported" is a normal result. Checks that could not run are listed with the reason.
4. **AI comment.** Runs after the findings appear, through the existing agent run: the local model's ranked
   suggestions and the Judge's verdict, marked as advisory. If the model is not running, the page says so and the rest
   of the result stands. A link opens the full run for those who want it.
5. **Report.** "Save as PDF" prints the result with file names, SHA-256, time and limits.

The page saves the reference under one reserved baseline name and replaces it on the next analysis.

**Navigation.** Analysis and Measured quality are the main entries. The other pages move under a collapsed
"Advanced" group. Nothing is deleted. The README leads with the narrowed title.

## Not doing

Root-cause claims, real plant or company data, a new or larger model, new dependencies, paid services, Excel input,
document (invoice or waybill) reading.

## Constraints

USD 0. Existing limits: 1 MB, 20,000 rows, 40 columns; distribution checks need at least 150 values. Turkish and
English, mobile layout, keyboard access, text-only rendering of file content. 100% branch coverage stays. Measured
quality numbers describe simulated scenarios, not the person's own files, and the page says so.

## Done when

Each example shows its expected result in the browser, a person's own two files work end to end, the PDF prints, and
CI is green.
