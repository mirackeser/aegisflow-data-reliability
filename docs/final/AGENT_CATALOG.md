# Agent catalog

The 36 roles as `src/aegisflow_dr/agents/registry.py` defines them (a test checks this table against the registry).
"Kind" is what the role really is in code:

- **control** (11): deterministic steps that run the run: plan, route, budget, store evidence, Judge,
  approval, policy, cost and feedback. No model.
- **rule** (20): deterministic checks on the files (profile, baseline comparison, sensor checks, probes, change
  points, sandbox, regression). Every finding comes from these.
- **llm** (3) and **hybrid** (2): may call the local model (Ollama `qwen3:4b`, loopback only).
  Its output is a suggestion: the Judge (A27) checks every claim against stored evidence and rejects the rest. With the
  model off, A23 and A29 give no suggestion and A30 still proposes its rule-based sensor corrections.

A role runs only when its trigger holds. Measured on the test sensor files without the model (in process): a healthy
file completes 30 of 36 roles (A31-A33 are skipped, there is nothing to correct); a calibration offset or a unit change
completes 33. A22 needs a run history or retriever, and A23 and A29 need the model: without it they report
"needs evidence" and change nothing. "Not connected" in a
trigger means the role exists but this installation has no such source (logs, CDC stream): it does not run, and the
Agent office page says so.

| ID | Role | Layer | Kind | Allowed tools | Runs when |
|---|---|---|---|---|---|
| A01 | Global Supervisor | orchestration | control | - | always: opens and closes the run |
| A02 | Investigation Planner | orchestration | hybrid | `local_llm` | always: rule plan, optional model wording of goals |
| A03 | Dynamic Agent Router | orchestration | control | - | always: selects at most 8 specialists by trigger rules (16 in a sensor analysis) |
| A04 | Dependency & Parallelism Planner | orchestration | control | - | always: dependency DAG into waves of at most 4 |
| A05 | Budget & Escalation Controller | orchestration | control | - | always: enforces run budgets |
| A06 | Investigation Recovery Coordinator | orchestration | control | - | after any FAILED agent; in a sensor analysis also a closing check |
| A07 | Pipeline Run Explorer | specialists | rule | `run_history`, `sensor_checks` | run history given; sensor: time column |
| A08 | Schema Drift Investigator | specialists | rule | `schema_diff` | baseline given |
| A09 | Data Contract Inspector | specialists | rule | `diagnose_csv`, `sensor_checks` | header matches the order contract; sensor: baseline given |
| A10 | Data Profiling Specialist | specialists | rule | `profile_csv` | always the first specialist |
| A11 | Freshness & Volume Analyst | specialists | rule | `baseline_compare` | baseline given |
| A12 | Log & Error Trace Analyst | specialists | rule | `sensor_checks` | only if logs are provided (none are connected); sensor: always (logger error codes) |
| A13 | Data Lineage & Impact Investigator | specialists | rule | `query_lineage`, `sensor_checks` | order extract; sensor: observations exist |
| A14 | SQL Transformation Analyst | specialists | rule | `run_batch`, `sensor_checks` | order extract; sensor: always |
| A15 | Incremental Load Investigator | specialists | rule | `profile_csv` | time column present |
| A16 | CDC & Replication Investigator | specialists | rule | `sensor_checks` | only if a CDC stream is provided (none is connected); sensor: baseline and time column |
| A17 | Data Type & Casting Investigator | specialists | rule | `profile_csv`, `baseline_compare`, `sensor_checks` | type mismatch in the profile or a schema role change; sensor: baseline given |
| A18 | Join & Cardinality Investigator | specialists | rule | `join_cardinality`, `sensor_checks` | second extract given and both are order extracts; sensor: time column |
| A19 | Reconciliation Investigator | specialists | rule | `run_batch`, `sensor_checks` | order extract; sensor: baseline and time column |
| A20 | Statistical Drift Investigator | specialists | rule | `baseline_compare`, `sensor_checks` | baseline given; sensor: change points, drift, context and the references' own variation |
| A21 | Cross-Source Consistency Investigator | specialists | rule | `consistency_compare`, `sensor_checks` | second extract given and both are order extracts; sensor: reference files given (pairs, relations, twin, shared outages) |
| A22 | Incident Similarity & Knowledge Agent | specialists | hybrid | `knowledge_retrieve`, `local_llm` | retriever or run history given |
| A23 | Root Cause Hypothesis Generator | reasoning | llm | `local_llm` | observations exist |
| A24 | Counter-Hypothesis Agent | reasoning | rule | `investigate_hypotheses` | baseline given and observations exist |
| A25 | Active Probe Planner | reasoning | rule | `investigate_hypotheses` | baseline given and observations exist |
| A26 | Evidence Collector | reasoning | control | - | always: stores results and input digests |
| A27 | Evidence Verification Agent | reasoning | control | - | always: the Judge checks every claim's evidence |
| A28 | Root Cause Ranking & Uncertainty Reviewer | reasoning | rule | `investigate_hypotheses` | A24 ran; sensor: compares the explanations with A21's sensor twin |
| A29 | Remediation Strategy Planner | remediation | llm | `local_llm` | accepted findings exist |
| A30 | Patch Proposal Agent | remediation | llm | `local_llm`, `sensor_checks` | A29 produced options and the case is an order extract; sensor: accepted findings exist |
| A31 | Sandbox Validation Orchestrator | remediation | rule | `profile_csv`, `diagnose_csv`, `sensor_checks` | A30 produced a proposal |
| A32 | Regression & Backfill Validator | remediation | rule | `sensor_checks` | A30 produced a proposal |
| A33 | Human Approval Coordinator | governance | control | - | proposals exist |
| A34 | Policy & Data Access Reviewer | governance | control | - | always, before any model call |
| A35 | AgentOps & Cost Analyst | governance | control | - | always, at the end |
| A36 | Evaluation & Feedback Curator | governance | control | - | always, at the end |

## The sensor chain of one analysis

1. A10 profiles the new file; A11, A17, A20 compare it with the reference baseline; A07, A09, A12-A16, A18, A19, A21
   run their sensor checks (time order, error codes, gaps, cross-sensor relations).
2. A20 also measures change points and slow drift inside the new file (`aegisflow_dr.segments`): where the level
   changes, whether as a step or gradually, and whether the change is larger than the healthy references themselves
   show. For each distribution shift it says which part of the file it comes from (`counterfactual`), whether the
   reference files differ from each other as much (`variation`) and whether the sensor keeps the usual level of its hour,
   weekday or operating mode (`profiles`). This is evidence beside the fixed rules, not a fault verdict. A21 adds where
   a relation between two sensors breaks (`relations`) and what the other sensors say each one should read (`twin`).
3. A24 and A25 test the candidate explanations with fixed probes; A28 ranks them and compares them with
   A21's twin: the same sensor, another one, or sensors that moved together (then the uncertainty is high: it may be the
   process). A23 may add a model suggestion.
4. A30 proposes a correction only for a supported unit change or calibration offset, and only when A20's evidence
   allows it (a strong step with flat sides, or no change inside the file). Gradual, uncertain or unproven changes go
   to a person with the reason. So does a sensor whose twin says it still goes with the others. When the
   twin singles out the sensor, the size and the start come from its gap to the other sensors (`twin_fix`).
5. A31 applies the proposal to a copy in memory and measures the SHA-256 of the original before and after; A32 checks
   that the copy has no new findings. A33 asks the person; nothing is written back to the file.
6. A27, the Judge, checks every claim of every role against the stored evidence; A26 keeps the evidence and digests.
