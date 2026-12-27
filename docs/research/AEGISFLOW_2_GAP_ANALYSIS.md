# AegisFlow 2.0 proposal: what exists, what is missing, what is built next

Phase 0 of the "AegisFlow 2.0" proposal (2026-12-26). The source code and tests were read for every module the proposal
names; documents were used only to find the code. "Exists" means implemented and tested on `main` (8d1b0e8).

## Test baseline on main (8d1b0e8)

Recorded before any change of this round: core unit tests with branch coverage, `apps/local` tests and every Node
test listed in `.github/workflows/check.yml`. The numbers are in the pull request of this round.

## Module by module

| Module | Exists (code) | Partly | Missing |
| --- | --- | --- | --- |
| A Relationship graph | A21 `sensor_team.cross_sensor`: pairs with reference \|r\| >= 0.5, broken when r moves by 0.3, best lag within ±12 and `timing_shift`. Page: relation map and fault timeline (`network.js`). | Whole-file correlation only: a break has no time interval. Every edge is inferred; there is no operator-declared relation. | **Rolling correlation and stability**, the **interval** of a break, **declared vs inferred** edges with provenance. DTW is not needed for these sizes. |
| B Physical constraints | Sensor dictionary (`label_store.py`): physical min/max and sampling interval per sensor, counted as problems. | Limits are per sensor only. | **Sensor-to-sensor rules** (one sensor at most another, expected direction of a relation), an **operating condition** for a rule, and a category for each finding: statistical, physical, relationship, insufficient evidence. |
| C Root cause investigation | `hypotheses.py`: 12 mechanisms, fixed probes, supporting and refuting probes, ranking, `genuine_change` always open, `none_supported` when nothing fits. A27 Judge checks claims against evidence. | Missing evidence is implicit (a mechanism with no probe stays open). | **Top-1 / Top-3** measured on planted faults; a broken relation is not yet a candidate. |
| D Case-based learning | `similar.py`: Jaccard over failure signatures of retained order-file runs. | Not over sensor analyses; no human verdict in the match. | Retrieval over saved sensor analyses that a person confirmed. Later. |
| E Adaptive baseline | Cycle period of the references (`segments._period`); several reference files pooled. | One reference set per analysis. | Daily / weekly / mode profiles. Later; needs real multi-season data. |
| F Predictive health | Slow drift across saved analyses (`svCreep`), sensor state (healthy → quarantine advised). | No projection. | A trend line with an interval. Later; never called failure prediction. |
| G Challenge lab | Challenge mode (8 single faults), challenge trial, layer benchmark (recall, precision, specificity, MCC, Wilson, McNemar). | One fault per file. | **Two faults at once, correlated faults, a clock shift of one sensor**, Top-1/Top-3, abstention rate. |
| H Explainability, counterfactual | Finding cards (what, where, how far), probe record, A30 proposal and A31 sandbox: the analysis run again on a corrected copy, the original untouched. | The sandbox *is* the counterfactual for a correction. | Nothing new needed beyond showing it as such. |
| Comparison methods | Range and three sigma on real data (`baseline-methods.md`). | | Isolation Forest / LOF need a new dependency; SWaT and WADI need registration; NAB needs a download. Each needs the owner's approval. |
| Agents | 36 catalog roles; sensor duties in `sensor_team.py`; independent A27 Judge. | | No new role is needed: relations stay with A21, rules with A09 (data contract). |

## Built in this round (before the presentation on 2026-12-28)

1. **Relationship intelligence (A).** `aegisflow_dr.relations` looks at every sensor pair that is related in the
   references, using rolling windows of the references' size.
   - Each edge records its stability (the share of windows that keep the relation) and its reference band.
   - A break is a run of at least two windows whose correlation leaves the band and is at least 0.3 from the reference
     median. It is reported with its first and last record.
   - Edges are `inferred` (from the references, with their values) or `declared` (from the sensor dictionary).
   - The page shows a "Window analysis" list under the relation map.
2. **Declared rules (B).** A sensor card may carry rules:
   - `at_most`: one sensor at most another plus a margin, optionally only while a third sensor is above a value;
   - `moves_with`: the expected direction of a relation.

   A broken rule is a *physical* or a *declared relationship* finding, with its records. When the references break the
   rule too, the page says so. Too few values is *insufficient evidence*, never a finding. Rules are edited under
   "Sensor cards", and saving a card keeps them.
3. **Benchmark (G, first part).** `aegisflow_dr.relations_eval` on 480 generated files per seed; the results are in
   `docs/evaluation/relations-benchmark.md`.
   - No false alarm.
   - The interval of a break is named.
   - It finds 17–18 late breaks that the whole-file rule misses.
   - It finds no fault that all detectors together miss.

   Top-1 and Top-3 of the explanation, and two faults at once, are still to do.

Each step has tests, including normal, negative and adversarial input, and its own measured numbers. No threshold was
changed after a measurement.

## Not built now, and why

- **DTW**: the files are aligned by record and time; lagged correlation covers the timing question at these sizes.
- **Adaptive baselines, forecasting, case retrieval**: they need several months of real, labelled sensor history to
  be tested honestly. Real company data needs the owner's and the company's approval.
- **Isolation Forest, LOF, public industrial datasets**: new dependency or download; asked for separately.
- **More agents**: the new duties fit existing roles (A21, A09).

## State on 2026-12-27

The research question, the experiments and the results are written up in Turkish in
[ARASTIRMA_BELGESI.md](ARASTIRMA_BELGESI.md).

The text above is the state of Phase 0. Since then all eight modules were built, each with its own measurement in
[`docs/evaluation/README.md`](../evaluation/README.md). The optional sensor twin with its what-if question was added last,
after the relation and rule modules were measured ([sensor-twin.md](../evaluation/sensor-twin.md)).

All methods, with Isolation Forest and LOF among them, were then compared on the same files
([methods.md](../evaluation/methods.md)). That run also covers the fault kinds that module G still missed: intermittent
faults, a replaced sensor, an offset with spikes, and the same fault on two sensors.

Reference profiles per hour, weekday, month and operating mode (module E) followed
([context-profiles.md](../evaluation/context-profiles.md)). They stand beside the fixed comparison and never replace it.
The monthly profile is only unit-tested, because no reference data over several years is available.

The agents now use the new evidence as well (section 4 of the plan), in the existing roles: A20 the counterfactual, the
context profile and the references' own variation, A21 the relation windows and the twin, A28 the twin against the
explanations, A30 the twin before a correction. That showed three errors, now fixed and measured
([reference-variation.md](../evaluation/reference-variation.md)).

The challenge page now offers these fault kinds too, except a late sensor clock
([challenge.md](../evaluation/challenge.md)): the sensors of its example file do not depend on each other, so a delay
would leave no trace there. The late clock is measured in [methods.md](../evaluation/methods.md).
