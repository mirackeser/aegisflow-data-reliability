# Implementation status and increment history

Latest implementation: increment 81, the person's verdict on a result, after increment 80's several new files at once, increment 79's sensor dictionary, increment 78's alerts for watched files, increment 77's period summary and report, increment 76's comparison, increment 75's folder watching and increment 74's reference library and history export, on top of increment 73's one-click start, real files, saved history and agent workflow (see the last sections). Increments 46 to 81 are recorded below; [increment 45](../archive/increment-45.md) remains the record of the retained evaluation campaigns.

This record distinguishes delivered capabilities from the original target architecture. The six-layer design, 36-role catalog and 16-week plan are reference targets, not a claim that all layers or roles are running.

## Delivered foundation

1. Preserved original Turkish architecture/PDF and diagrams, a separate English engineering repository and the previous prototype's history. Apache-2.0 licensing and distribution notices are in place.
2. Deterministic synthetic CSV diagnosis: schema drift, missing data, duplicates, amounts, exact input hashes and evidence locators.
3. Real source/staging/mart execution in memory, packaged SQL, count/amount reconciliation and declared dataset lineage.
4. Host-owned tool grants, strict requests, input/call/deadline budgets and sanitized tool outcomes.
5. Local SQLite incident/evidence persistence, retained run artifacts, integrity/replay/version checks, idempotency and explicit recovery/migration.
6. Closed coordination contracts, capability routing and bounded DAG. A26 retained-read and A27 deterministic verification are executable capability slices. All 36 catalog roles are contract-bound executors in the agent runtime (increment 64), most wrapping deterministic modules, five with an optional, advisory local model.
7. Local durable review queue: leases, fenced commits, bounded retries/backoff, cancellation and crash recovery.
8. TLS 1.3 certificate validation, server/client leaf pins, exact resource grants and pinned-IP read-only HTTPS transport. Production issuer operations remain gated.
9. Official A2A 1.0 stateless review profile tested through the SDK over real temporary mTLS; no deployed general task server.
10. Official MCP 2026-07-28 local tool profile: three tools, grant-filtered discovery, bounded results and shared policy lifetime; no remote endpoint.
11. English PR-based delivery, Python 3.11/3.12/3.14 CI, installed-package checks, dependency auditing, full-history/PDF secret scanning and file hygiene. Increment 11 has 309 distinct passing tests; critical coordination/workflow/security/integration coverage is 100%, whole application rounds to 98%.

## Ten-component architecture reality

- MCP: local official SDK tools implemented; authenticated remote transport and operational quotas pending.
- A2A: official stateless review implemented; remote durable Task lifecycle, delivery and production hosting pending.
- LLM: offline advisory contracts, minimized versioned prompts and durable trusted-host token/cost/deadline admission are implemented. Offline dispatch, cooperative streaming, bounded retry and durable routing are implemented. Pinned signed mTLS gateway I/O is implemented; actual provider tokenization/pricing and vendor qualification remain pending; no live provider calls enabled.
- RAG: retrieval adapters, tenant/source filtering, provenance/citation checks and retrieval evaluation are planned.
- CAG: bounded context caching, identity-aware keys, invalidation, confidentiality and prompt-version isolation are planned.
- Contracts: existing business JSON Schemas, official protocol models and MCP tool schemas implemented; specialist/model-specific contracts pending.
- Certificates/security: tested mTLS and exact resource/egress controls implemented; managed issuance, rotation/revocation operations, JWT/OAuth, production tenant/audit/rate controls pending.
- TAG: local deterministic capability routing/DAG implemented; semantic routing and distributed assignment pending.
- Connections: bounded HTTPS/A2A plus local MCP implemented; production queues/streams, backpressure, observability and distributed delivery pending.
- Judge: independent deterministic retained-evidence checks implemented; advisory LLM Judge and independent calibration/benchmarking pending. A model Judge will not override deterministic policy or authorize writes.

## Ordered next steps before interface work

1. Evaluation foundation: versioned cases/labels/metrics, development versus held-out family separation, leakage checks and frozen deterministic baseline. Report per-family errors, false positives/negatives and abstentions instead of a single unsupported accuracy number.
2. Model contracts and provider-neutral adapter: structured claims/citations, model/prompt version capture, token/cost/latency budgets, controlled routing/fallback and fail-closed handling. Set acceptance thresholds before inspecting held-out results; agree provider/data-residency/spending constraints before live calls.
3. RAG/CAG: enforce source provenance, tenant filtering, retrieval metrics, cache isolation/invalidation and prompt-injection resistance; use the evaluation gates from step 1.
4. Advisory LLM Judge and specialist increments: independently labeled evaluation, calibration/abstention, adversarial cases and specialist-specific contracts. Activate roles only as their tests and operational boundaries are ready.
5. Production protocol/API operations: authenticated ingress, issuer/secrets delivery, revocation/rotation, tenant access, audit/rate limits, remote task lifecycle, outbox/inbox/idempotency, capacity/backpressure and recovery exercises. These may progress alongside steps 1–4, but external provisioning needs explicit deployment decisions.
6. Investigation interface: build the premium accessible workspace only after stable authenticated APIs, evidence explainability and measured quality gates exist. Controlled remediation stays behind human approval and separate rollback tests.

## Accuracy and operational decisions

Current evaluation consists of ten labeled development and eight public synthetic validation scenarios with zero LLM calls. No independently sealed held-out benchmark or measured model accuracy exists yet. Passing tests and code coverage do not establish real-world root-cause inference quality.

No approval is needed for the next offline simulated adapter increment. Provider/model selection, data residency, live API spending, production certificate issuer/hosting and access to enterprise datasets require concrete choices before activation. Production exposure and remediation writes remain separately gated. No shared history rewrite or repository archive/rename is required for this work.

## Update after increment 12

Versioned suite/prediction/report contracts and a frozen public synthetic validation baseline are implemented. The original 10 development cases remain unchanged; eight new validation cases are split by curated family/group/content checks. Label projection, explicit confusion/FP/FN, abstention/error/coverage metrics and exact deterministic regression gates are tested. 327 distinct tests pass; benchmark scorer/runner/report coverage is 100%. The module CLI is exercised in subprocess and installed checks.

Current fixture agreement is 10/10 development and 8/8 public validation with zero model calls. These inspected public cases are not independently sealed held-out data, and no model accuracy exists yet. Next: provider-neutral prediction/evidence contracts, acceptance/sealed-evaluation process and budget/abstention rules before provider activation. Earlier ordered steps remain targets; the public baseline completes only the local evaluation-contract portion of step 1.

## Update after increment 13

Repository security/hygiene review and known-vulnerability dependency audit are complete within the documented scope. Offline provider-neutral metadata/response contracts now bind advice to a unique host request and verified retained evidence; the deterministic Judge controls scoped acceptance. 341 distinct tests pass; new advisory statement/branch coverage is 100%. No live model or calibrated model accuracy is introduced.

The agent connection/state map in docs/agents/README.md describes implemented A26/A27 capability slices, current queue snapshots and the future authenticated live observer. Next: bounded evidence-context selection/redaction, prompt assembly, provider-neutral accounting/timeout/cost admission and acceptance/sealed-evaluation rules before live provider activation.

## Update after increment 14

Allowlisted evidence context and versioned offline prompt preparation are implemented around the existing advisory gate. Raw source/business identifiers/amounts and arbitrary report/header text are excluded, with host byte limits, context/schema/policy/input hashes and cross-read record binding. Counts, operational IDs and digests remain intentional metadata. 359 distinct tests pass; advisory statement/branch coverage remains 100%. No provider calls or model accuracy are measured.

Next: provider-neutral usage reservation/accounting, token/cost/time admission and bounded retry/fallback before approved provider activation and sealed evaluation. Byte limits do not replace provider tokenization/billing or runtime deadlines. Agent scheduling, production identity/operations and interface gates remain unchanged.

## Update after increment 15

Durable usage admission/accounting now uses a separate local SQLite database with host-owned lifetime scope, exact input/model/quote binding, atomic token/cost holds, one-shot start, original request deadlines, bounded attempts and exact integer settlement. UNKNOWN or crash-left in-flight reservations stay held and block another attempt for that request. 387 distinct tests pass; usage and combined advisory statement/branch coverage are 100%. No model calls or accuracy measurements are introduced.

Next: offline simulated provider-neutral dispatch, typed adapter results, remaining transport deadline/output-cap enforcement and bounded retry/backoff. Cross-model fallback needs a shared logical-operation budget and newly bound prepared request; it is not silently enabled by per-request accounting. Provider tokenization/pricing validation, sealed evaluation, production identity/operations and interface gates remain pending.

## Comprehensive verification and inventory — 2026-11-11

The executable main revision after PR #17 was rechecked: 374 application + 13 security/hygiene tests pass; eight freshly built/installed distribution checks and the installed public benchmark CLI pass. Critical coverage gates remain 100%. Whole-application statement coverage is 2641/2681 (98.5080%); branch coverage is 789/822 (95.9854%). Remaining defensive storage/CLI/validation coverage is explicitly tracked in work package A04 rather than reported as 100% application coverage.

The [complete implementation inventory and roadmap](implementation-and-roadmap.md) lists 19 delivered inventory steps, all 36 role statuses and 84 remaining work packages with dependencies and activation gates. Active layer/reliability prose was corrected where it still described delivered evidence persistence as future work. Original architecture/PDF/catalog and executable source remain unchanged. No new product capability or measured model accuracy is claimed by this documentation review.

## Update after increment 16

B01/B02 now have a working trusted synchronous adapter boundary with immutable input, one-shot durable start, usage settlement and independent response review. B03 still needs actual provider tokenization/pricing verification; B04 still needs transport-level hard limits and cancellation. The wrapper propagates limits and rejects late/oversized returned results; it cannot interrupt arbitrary host Python. 402 tests pass; dispatch statement/branch coverage is 100%. See [dispatch ADR](../adr/0017-one-shot-advisory-dispatch.md). The 84-package inventory above is the review-time baseline; this update records subsequent progress without declaring complete provider execution. Next: bounded simulated transport and typed failure classification before retry/fallback.

## Update after increment 17

Trusted known failure classification and settlement are implemented, with ambiguous outcomes retaining full holds. 409 tests pass; no automatic retry or transport preemption is claimed. See [increment 17](../archive/increment-17.md). Next: bounded transport/cancellation simulation before controlled retry.

## Update after increment 18

Stage B: B01/B02 local foundations and B05 classification are working; B03 remains partial; B04 now has bounded cooperative streaming with timeout/cancellation closure and conservative holds. 425 tests pass; stream statement/branch coverage is 100%. See [increment 18](../archive/increment-18.md). These increments do not equal completed sequential work packages or a measured project percentage. Next B06: bounded retry/backoff; real provider I/O, shared fallback budgets and sealed evaluation remain pending.

## Update after increment 19

B06 now has bounded same-model retry/backoff under the original deadline and durable admission. 443 tests pass; retry statement/branch coverage is 100%. Repeat/restarted operation keys cannot automatically resume or resend. See [increment 19](../archive/increment-19.md). Next B07/B08: shared logical-operation/fallback scope and audited recovery; B03 provider-specific quoting and sealed model evaluation remain gates. No live model or UI is enabled.

## Update after increment 20

B07 now has a dedicated shared-ledger total-attempt/deadline/unresolved-call guard and a runnable offline demonstration. 452 tests pass; legacy JSON is preserved. B07 remains partial: persisted operation/evidence/model eligibility and automatic fallback are pending. See [increment 20](../archive/increment-20.md). This is development increment 20, not work package 20/84.

## Update after increment 21

B07 now persists operation identity, incident/run/evidence/context/schema binding, model eligibility and the original deadline in a new version 2 ledger. Legacy ledgers are preserved. 467 distinct tests pass; binding/usage statement and branch coverage is 100%. See [increment 21](../archive/increment-21.md). Next: bounded approved-model routing with persisted outcomes; audited recovery and independently measured model quality remain gates. Development increment 21 is not work package 21/84.

## Update after increment 22

Local B07 controlled routing is implemented: approved ordered candidates, shared limits, durable outcomes, single-owner dispatch, historical replay and no automatic recovery from ambiguity. Only settled retryable technical failures permit model switching. 493 distinct tests pass, with critical statement/branch gates at 100%. See [increment 22](../archive/increment-22.md). Next B08 is audited reconciliation/recovery; live model quality remains unmeasured and must pass independent sealed evaluation. Development increment 22 is not work package 22/84.

## Update after increment 23

B08 now has consistent read-only recovery evidence with fixed reason codes, accounting and canonical digests. No resend/refund or reconciliation write authority is introduced. 505 distinct tests pass; new module statement/branch coverage is 100%. See [increment 23](../archive/increment-23.md). Next: bound operator decisions and provider usage attestations. [Live output milestones](../archive/live-output-milestones.md) separate current offline output, C05 live response, C08 quality acceptance and later UI.

## Update after increment 24

Self-review reproduced and corrected missing event/plan/attempt correlation in recovery assessment. Bound advisory review requests now reject stale snapshots and preserve all usage holds. 512 distinct tests pass; new recovery code has 100% statement/branch coverage. See [increment 24](../archive/increment-24.md). Authenticated identities, durable decisions and provider usage attestations remain the next B08 scope; no reconciliation write or measured model accuracy is claimed.

## Update after increment 25

C03 first slice prioritized: executable strict quality gate with candidate 95% overall/class/family targets, sample support, independent provenance and zero error/unsupported-claim rules. 536 distinct tests pass; no live model result is claimed. See [increment 25](../archive/increment-25.md) and [recurring engineering review](../archive/engineering-review.md). B08 remains partial; real sealed data, independent annotation and activation enforcement remain pending.

## Increment 26 prepared — pending dependency and CI

C01/C02 now have offline label-free source manifests, known split-overlap/repeated-group checks and exact dual-review annotation reconciliation. Disagreement exports no quality cases; agreement does not approve provenance or activate a model. 550 distinct tests pass locally, including 14 new curation tests; critical statement/branch gates remain 100%. See [increment 26](../archive/increment-26.md) and [curation data flow](../contracts/evaluation-curation-v1.md). PR #28 and this dependent change must pass CI before delivery. Authenticated independent curators, protected sealed storage/access, adjudication and real model measurements remain pending.

## Increment 27 — statistical acceptance support

Registered protocol v2 adds exact binomial support and a simultaneous significance budget for all overall/class/family metrics. Sampling assumptions must be explicitly approved; defaults block. Observed 95% success alone can no longer satisfy v2. V1 records remain compatible. Local verification: 566 distinct tests, critical statement/branch coverage 100%; PR/main CI remain delivery gates. See [increment 27](../archive/increment-27.md). Independent authenticated curation, protected holdout, selection governance and actual model evaluation remain next; B08 and UI prerequisites are unchanged.

## Increment 28 — verified curation retention

Local private snapshots now retain exact source and annotation artifacts, including disagreements. Every read checks an external trusted digest and recomputes curation semantics. 577 distinct tests are covered by delivery gates. This is local integrity/retention; authenticated identity, encrypted storage, access separation and independent evaluation remain next. See [increment 28](../archive/increment-28.md).

## Increment 29 — adversarial review and reader hardening

Local schema substitution and metadata resource bounds were reproduced/reviewed and hardened before expanding curation authority. Seven new adversarial test methods cover storage and message attacks; 584 distinct tests are subject to the delivery gates. See [increment 29](../archive/increment-29.md) and [finding, fix and remaining boundaries](../adr/0029-curation-reader-security-hardening.md). Authenticated curation, protected storage and deployment security remain next.

## Increment 30 — system QA and report consistency

Full regression/installation review reproduced a report-reader consistency defect and fixed it by recomputing metrics and the regression gate against the frozen suite. Six new methods plus installed negative verification cover forged and stale report values. 590 distinct tests pass locally; critical coverage is 100%, whole-application statement coverage 98.8707% and branch coverage 96.9101%. Historical snapshots are labeled; stale routing/milestone prose is corrected. See [increment 30](../archive/increment-30.md) and [ADR-0030](../adr/0030-recomputed-benchmark-report-validation.md). A04 and production/model activation gates remain explicit.

## Increment 31 — A04 defensive coverage closed

A04 now covers the previously unexecuted 40 statements and 33 branch exits through 21 negative/integration/fault-injection methods. Full application coverage is 3542/3542 statements and 1068/1068 branch exits, 100%, with no exclusions; CI enforces the full gate. 611 distinct tests pass locally. Product source and archived artifacts are unchanged. See [increment 31](../archive/increment-31.md). Next: authenticated curation identity and protected storage; model/production activation remains separately gated.

## Increment 32 — dataset-scoped annotation signing keys

Detached Ed25519 envelopes now bind exact annotation/manifest/reviewer/key/time under trusted-host grants before consensus. Two distinct reviewer names and keys are required; scope, expiry/revocation and tampering fail closed. 625 distinct tests pass locally; full application coverage remains 100%. This authenticates granted key possession, not human independence or durable protected storage. See [increment 32](../archive/increment-32.md) and [authentication contract](../contracts/curation-authentication-v1.md). Next: protected retention of signed evidence/trust provenance and organizational identity integration.

## Increment 33 — durable signed curation evidence

A separate local format retains exact signatures, annotations, sources and the public grant policy under an external digest. Reopening reconstructs original integrity and requires current host grants, revision and signature validity. No stored key becomes authority; expired/revoked/changed policy blocks label export. Legacy unsigned records remain unchanged. 641 distinct tests and full application coverage apply. See [increment 33](../archive/increment-33.md). Next: confidentiality, curator/evaluator access separation and managed identity/key policy. Model activation and UI gates remain open; the [milestones](../archive/live-output-milestones.md) record conditional effort estimates.

## Increment 34 — encrypted signed evidence

All signed source/annotation/envelope/policy artifacts are encrypted before persistence with a host-supplied key. Current signing authority remains mandatory after decryption. 653 distinct tests and full application coverage apply. See [increment 34](../archive/increment-34.md) and [encryption contract](../contracts/encrypted-curation-v1.md). Managed key authorization and curator/evaluator access separation are next. The [milestones](../archive/live-output-milestones.md) now include a conditional November 11-intensity estimate.

## Increment 35 — scoped evaluator authorization

Trusted-host grants now bind evaluator identity, encrypted snapshot, key, policy and time before key resolution. Six new methods verify denial and encrypted read behavior. See [increment 35](../archive/increment-35.md). Managed identity, current durable key policy and process separation remain next.

## Increment 36 — durable authority and audit

Persistent evaluator grants, terminal revocation and transactionally committed access outcomes are delivered together. Twelve new tests cover denial, reopen, audit failure and concurrent revocation. See [increment 36](../archive/increment-36.md). Identity enrollment, managed key lifecycle and process isolation remain next.

## Increment 37 — verified identity and key versions

Actual verified mTLS peers now map to durable principal/grant/key bindings. Persisted binding-scoped identity/key disable, exact material checks, certificate renewal and new-key/new-snapshot transitions are tested together. 687 distinct tests apply. See [increment 37](../archive/increment-37.md). Global key policy/lifecycle audit and restore safety remain next; issuer/KMS operations and process isolation are still open.

## Increment 38 — shared key control and restore guard

One terminal key disable now affects all bindings using the shared policy. Hash-linked lifecycle events and an externally retained current checkpoint reject old database restores before key resolution. 701 distinct tests apply. External checkpoint freshness/publication remains a host prerequisite; see [increment 38](../archive/increment-38.md).

## Increment 39 — checkpoint publication and recovery

Managed disable now commits an exact intent before policy mutation, blocks reads while pending, and publishes only the verified successor. Recovery handles a tested process exit after policy commit without duplicate events. 716 distinct tests apply. See [increment 39](../archive/increment-39.md); control-state custody remains a deployment prerequisite.

## Increment 40 — investigation workspace and honest execution view

The local interface was rebuilt as a dark multi-page workspace around one vertical slice: validate a source, investigate grouped findings with affected records, evidence and downstream impact, and record human decisions. New deterministic modules compute schema discovery with suggested (never auto-applied) mappings, exact quality dimensions, decimal amount exposure and duplicate-pattern observations (`analysis.py`), and a dependency/reason-coded execution plan from the real tool trace (`execution_view.py`). Per-finding references reuse the existing revision-bound knowledge store. 825 Python tests, 20 local-app tests and JavaScript presentation/workspace/i18n assertions pass; package coverage remains 100%. This is a deterministic local inspection: no live model, root-cause inference, enterprise connector or measured model accuracy is claimed.

## Increment 41 — read-only connected folder source

An opt-in `--source-dir` exposes CSV and SQLite files from one folder through `connectors.py`: listing-matched names only (no traversal or symlinks), read-only SQLite with an authorizer and query deadline, bounded exports with explicit sampling provenance, and the same deterministic inspection as an upload. The Data sources page gained a "Connected folder" flow reusing structure validation and confirmed mappings; runs and reports are labelled "Connected source". Tests cover traversal, symlinks, write refusal, size and row limits, timeouts and the HTTP boundaries, with 100% branch coverage on the module. Network databases, credentials and scheduled collection are not implemented.

## Increment 42 — record-level evaluation of the deterministic checks

`check_evaluation.py` generates 1,120 synthetic cases (40 base tables x 28 injected patterns, including hard negatives such as case-different identifiers, blank identifiers and valid edge amounts) whose ground truth comes from the injector, not from the checks. Base tables are hashed into development, validation and held-out splits as whole groups; a leakage check reports shared groups, payloads and records. It reports per-check true/false positives and false negatives, precision and recall with explicit denominators and Wilson intervals, and error categories. Tests run six deliberately broken detectors and require the corpus to expose each, and a committed report (`docs/evaluation/latest.md`) is tested against the code. Both shipped detectors score 100% on all three splits with no tuning between them; that is a regression guard for rules the corpus was built from, not evidence about real data, unseen fault kinds or any model.

## Increment 43 — change monitor and execution timeline

`monitoring.py` derives per-source series and rule-based change alerts (quality, new failing checks, schema change and restoration, row count, average amount, recovery) from retained inspections; every value is an exact count from the analysis and a source needs two inspections. The Overview and Reports pages show a multi-series change monitor with marked inspections and plain-language sentences (TR/EN); Execution flow shows a measured timeline from real event timestamps and a staged, animated capability graph. A real sample sequence exposed a rule defect (a repaired schema was labelled as degradation), fixed by separating `SCHEMA_RESTORED`. Package coverage stays 100%. Drift rules are fixed thresholds, not statistical tests or root-cause inference.

## Increment 44 — check accuracy page

A new Check accuracy page and `GET /api/evaluation` surface the record-level evaluation (increment 42) inside the workbench in Turkish and English, with the same limits stated next to the numbers. Executive-summary and print-ready report polish remain open.

## Increment 45 — report executive summary and print layout

The downloadable HTML report opens with an executive summary built only from the retained analysis: verdict, records and customers affected, valid amount in affected records, amount that could be counted twice, where to look first, quality-dimension bars (ratios floored, never rounded up), the change since the previous inspection of the same source, and counts of review decisions. It prints on A4 (use the browser's Print to save as PDF; the report allows no scripts). Turkish and English, escaped against injection, and absent when a run has no retained analysis. The report still makes no model or root-cause claim.

## Increment 46 — capability map

A Capability map page and `GET /api/capabilities` show all 36 design-catalog roles with an honest status: 7 implemented, 6 partly implemented (each with its stated limit), 1 unavailable (root cause needs a model), 1 disabled (read-only policy) and 21 planned. Every claim is tied to named code that a test resolves. Next: implement further deterministic roles one at a time, each with its own evaluation, before it is shown as running.

## Increment 47 — cross-source consistency (A21)

`consistency.py` compares two order extracts by identifier and reports identical, differing (per column), one-sided and ambiguous records, with masked bounded samples. A randomized test injects known one-sided, amount and customer differences into 60 table pairs and requires exact recovery; writing it exposed a real defect (an id repeated in only one source was reported as one-sided), fixed by excluding ambiguous ids from both sides. The Data sources page gained the comparison panel and `POST /api/source/compare`; the Capability map now lists A21 as implemented (8 implemented, 20 planned). It compares only the order contract columns, and only sources inside the connected folder.

## Increment 48 — join cardinality and fan-out (A18)

`cardinality.py` profiles key repetition and computes the exact effect of joining two connected order extracts on `order_id`: relationship per shared id, join row count, extra rows and amount inflation per side. Tests compare the closed-form figures with a brute-force nested-loop join over 80 random table pairs and keep 100% branch coverage. The compare endpoint returns it as `cardinality` and the Data sources page shows a Join safety section in English and Turkish. The capability map now lists 9 implemented, 6 partial, 1 unavailable, 1 disabled and 19 planned roles. Limit: two extracts by order id only; no foreign-key discovery and no connection to a warehouse.

## Increment 49 — similar earlier inspections (A22, partial)

`similar.py` builds a failure signature (failing checks plus schema issues) for each retained inspection and finds earlier ones with at least 50% Jaccard overlap, most similar first, at most three. The workbench snapshot returns `similar`, and the Investigations page shows a panel in English and Turkish with a button to open the earlier inspection. Tests keep 100% branch coverage. Browser check: two `null_total` samples find each other and a `duplicate_order` sample matches neither. The capability map now lists 9 implemented, 7 partial, 1 unavailable, 1 disabled and 18 planned roles. A22 is partial because it searches only the retained inspections of this workbench, with exact matching; it is not semantic search and not production RAG.

## Increment 50 — platform component audit

Audit of the ten committed components against the code. Result: nine are partly built and tested (MCP and A2A with the official SDKs, offline LLM contracts and accounting, lexical RAG references, strict contracts, mTLS and grants, capability routing, a read-only connected folder, a deterministic Judge) and CAG is not built; the only cache is a short-lived retrieval-result cache. None talks to a live service and no model has ever been run, so no model accuracy exists to report. `platform_map.py` records this with anchors that a test imports, `GET /api/platform` serves it and the Agents page shows it in English and Turkish. Next gates, in order: retrieval evaluation with provenance for RAG, then isolated cache keys for CAG, both deterministic; a measured model result needs a model run on a held-out labelled set and the user's approval of any download.

## Increment 51 — measured reference retrieval (RAG baseline)

The six built-in reference documents moved to `reference_documents.py`. `retrieval_eval.py` measures retrieval on 32 labelled queries. First measurement found a defect: function words such as `the` counted as evidence, so 67% of out-of-scope queries returned documents. Dropping function words from both sides brought that to 0% (0/6, interval up to 39%). Results now: same-wording queries 18/18 right first; paraphrase queries 3/8 right first and 4/8 in the top three (wide intervals); out-of-scope 6/6 correctly empty. Tests pin these figures, prove results never leave the granted sources or tenant, verify every returned citation and show the measurement reacts to a broken retriever. Limits stay explicit: authored with the corpus in view, English reference text only, no embeddings, no ingestion, no generated answers. Next: tenant- and version-isolated cache keys (CAG), then document ingestion with provenance.

## Increment 52 — isolated context cache (CAG building block)

`advisory/context_cache.py` adds a bounded cache of prepared evidence contexts. Entries are found only by exact identity (tenant, kind, version, evidence digest, scope), never by a hash of them, so another tenant, grant set, prompt version or changed evidence cannot reach them. Stored bytes are re-hashed on every hit and a mismatch rebuilds the entry; entries expire at the TTL, are evicted least-recently-used by count and bytes, and can be invalidated by tenant, kind, version or evidence digest. `PreparedAdvisory` can use it through an optional `cache` argument; the cached context is identical to the uncached one. A 600-step randomized workload checks that no identity ever receives another's bytes. CAG is now partly built: it is a cache primitive, not a model key-value cache, so no latency or cost saving is claimed and nothing is generated. Next: document ingestion with provenance for RAG, then the first measured step toward a model result once a model is approved.

## Increment 53 — knowledge base with provenance (RAG ingestion)

`knowledge_base.py` lets the operator add text documents to the reference collection: bounded size and count, NFC normalisation, control characters rejected, slug names with Turkish letters handled (a defect found by tests: the dotless i vanished from names), built-in names reserved, content-hash revisions, atomic 0600 persistence and re-validation on load so a hand-edited file cannot bypass limits. Search returns verified citations; an edited document invalidates old citations. A property test ingests 50 synthetic documents and finds each by its own marker phrase (50/50, which says the plumbing works, not that retrieval is semantically good). The Knowledge page gained add, remove and search in English and Turkish. Browser check also confirmed hostile text renders as text only, and fixed a raw translation key and a mobile column that hid the Remove button. Limits: text only (no PDF or Word parsing), no chunking, no embeddings, no generated answers. Next: chunking with per-chunk provenance and an extended retrieval evaluation, then the model-approval decision.

## Increment 54 — passages with exact spans and a measured comparison

`chunking.py` splits documents into passages (paragraph-aware, at most 800 bytes, sentence-end cuts, enormous words cut on character boundaries). A review found an overshoot case (a long sentence followed by a long word could leave a window over the limit); the cut is now a loop, and a 250-document property test checks exact spans, the byte limit, no overlap and full coverage. `Knowledge.retrieve_passages` and `verify_passage` add passage-level citations; document-level retrieval is unchanged, and built-in documents are single passages. Knowledge-base search now returns passages with their span. `passage_eval.py` compares whole-document and passage retrieval on 12 generated documents and 96 queries per group: with four distinctive words both find the right document 96/96 and the returned context shrinks from 2018 to 250 bytes with the exact span; with two words the passage method found the right document 94/96 versus 90/96, which is not shown to be a real difference (intervals overlap). The corpus is synthetic word lists, so no claim is made about real documents. Next: the model-approval decision, because no further measurable quality gain is available without a model or real documents.

## Increment 55 — model selection dossier (decision preparation)

`docs/decisions/model-selection-dossier.md` records the sandbox limits (2 CPUs, about 7 GB RAM, no GPU, model hosts unreachable), a licence-first shortlist of Apache-2.0/MIT open-weight families, the evaluation protocol (held-out labelled set, Wilson intervals, calibration, operator-set thresholds) and the three decisions needed from the operator. Documentation only: nothing was downloaded or run, and no accuracy is claimed. Licence facts come from third-party summaries and must be re-checked against model cards. Next: operator decision on where a model runs and on labelled data (C01–C04).

## Increment 56 — dependency SBOM and licence check (A05, partial)

`supplychain.py` resolves the transitive closure of the declared runtime and optional dependencies from installed metadata, writes a deterministic CycloneDX-shaped SBOM (no timestamp or serial, so equal inputs give equal bytes) and applies a fail-closed licence check: unknown licences, parentheses and unrecognised operators are rejected, `A OR B` passes if either side is allowed. `tools/check_supply_chain.py` runs it in CI before the tests. The first real run found 4 packages whose licence was only in the free-text `License` field (now read) and one package under MPL-2.0 (certifi), reported as REVIEW rather than silently allowed: whether MPL-2.0 is acceptable for this project is an operator decision. Platform-specific dependencies (pywin32, and others) are listed as conditional, not as gaps. Limits: the SBOM describes the environment it runs in, it is not a lock file, it does not scan for vulnerabilities (`pip-audit` does) and licence text is taken from package metadata, not legal review. Open in A05: lock files, build-dependency pinning, container digests.

## Increment 57 — deterministic route clock in tests (flaky test fixed)

A recovery test failed once on a slow CI runner. Cause: `execute_route` compares a real monotonic clock with a 1 s budget (deadline 2000 ms minus wall start 1000 ms), so a one-second stall mid-route stopped it after one event and broke the test's precondition. Reproduced by injecting a real 1.2 s delay into dispatch (failed before, passes after). `RoutingTests.setUp`, which the routing, recovery, integrity, authority, reconciliation and accounting tests share, now freezes the default clock; tests that exercise clocks still pass `clock=` explicitly. Test-only change: production behaviour is unchanged, 950 tests at 100% coverage.

## Increment 58 — model decision recorded

The operator decided the model stays a simulation for now, may connect real sensors later through an internship company, and approves a download only when at their own computer and stated at that time. The dossier records this; labelled real data is deferred until a real model or sensor data exists. Documentation only; nothing downloaded or run. Next: deterministic simulation-side work (D04 schema registry, F04 hypothesis contracts).

## Increment 59 — schema registry (D04)

`schema_registry.py` keeps numbered, append-only schema versions per subject. Each version commits to its predecessor by hash, and loading a saved registry re-verifies every hash, so an edited file cannot forge history (the local store sets such a file aside as `schemas.rejected.json` instead of trusting or overwriting it). `diff_columns` reports added, removed, widened and narrowed types, reordering and possible renames: removal and type widening are BREAKING, additions and narrowing are COMPATIBLE, a column with no values gives no type evidence, and a possible rename is a hint that is never applied. A subject can pin a contract version, and a new observation is compared with it (CONFORMS, DRIFT_COMPATIBLE, DRIFT_BREAKING). The Data sources page shows the panel after file validation in English and Turkish. Checks: 400 random schema pairs against symmetry properties, every single hash field edit rejected on load, four mutants all caught, 975 package tests at 100% coverage, 85 local tests, and a browser run on desktop and mobile with no overflow or console errors. Limits: types are inferred from the sample that was read, not declared by the data owner; positional readers are not protected from reordering; the registry stores column names and types only, never values; live database schemas are not covered. Known and unrelated: the local-app test run prints ResourceWarnings about unclosed SQLite connections that already existed before this change.

## Increment 60 — generic profiling and time-series checks with a held-out measurement (D05)

`profiling.py` reads any CSV within hard limits (1 MB, 20,000 records, 40 columns) and reports per-column role and statistics plus ten deterministic checks, each naming exact 1-based records: many empty values, wrong-type values, duplicate rows, constant columns, isolated jumps, flat lines, repeated timestamps, out-of-order timestamps, time gaps and mixed time zones. The Data sources page has a bilingual "Profile data" panel (`POST /api/profile`).

`profiling_eval.py` measures it on nine kinds of injected fault in generated series, scored by record against the injector's truth, with development, validation and held-out groups and Wilson intervals (`docs/evaluation/profiling.md`, kept in sync by a test).

What the measurement taught, and what was changed because of it:
- A local-median (Hampel) outlier rule gave false alarms in 5 of 31 development series: slow curvature in low-noise seasonal signals biased its residuals, worst at the series ends. It was replaced by second differences, which removed the false alarms.
- Unit tests then showed that a jump in the very first or last value was blamed on its neighbour (record 2 or 99). That is now only accepted with the full spike signature; first and last values are never flagged.
- The flat-line finding counted only the last record of a run; it now lists every record in the run.
- The threshold K=4.5 came from a false-alarm design target (about 1e-5 per clean Gaussian value), not from the small-spike score. The held-out split then showed one false flag in 15,300 clean values (about 1.9e-5 overall, 95% interval up to 1e-4), higher than the target. K was not changed after seeing held-out, and the report states this.

Held-out results (17 series): large spikes 51/51, flat lines 204/204, gaps, repeated and out-of-order timestamps and corrupted values all found, null bursts 17/17 by column, small spikes (4 to 6 noise units) only 17/51 by design. Limits: synthetic series from one family (trend, one seasonal wave, Gaussian noise), fault kinds chosen by the same authors who wrote the checks, no real sensors, no language model, no root cause. Real sensor noise is usually heavier-tailed, so expect more false alarms than measured here. 1027 package tests at 100% coverage, 86 local tests, browser run on desktop and mobile in EN and TR.

## Increment 61 — level-shift check, found by measuring a gap (D05b)

Probing the profiler with a persistent step (what a recalibrated or replaced sensor produces) showed that 43 of 60 series with a large step were reported as an isolated jump, often on the wrong record, because a step leaves an equal and opposite pair in the second differences. A new `level_shift` check looks at first differences: a single large difference with no opposite partner is a step, an adjacent opposite pair is a spike. Records that belong to a step are excluded from the outlier check. The step is reported on the first record at the new level, with its size.

Two new injected fault kinds measure it (`level_shift_large` 10 to 15 noise units, `level_shift_small` 3 to 5). Held-out (17 series): large steps 17/17 located exactly; small steps 1/17 by design. The check reuses K=4.5 and a partner ratio of 0.5 fixed before measuring; nothing was tuned on development or held-out for it. Held-out had already been scored for the older kinds, so only the two new kinds are a first look; the report says so.

An honest limit it exposed: at low signal-to-noise the two shapes overlap. A 4 to 6 unit spike was once read as a step and a 3 to 5 unit step once as a spike on development, and held-out shows one such case; these appear as unexpected findings in the small-kind rows rather than being hidden. Tests add mutants for a missing step check, a missing partner rule and a missing step exclusion, each caught. 1035 package tests at 100% coverage, 86 local tests, browser run on desktop and mobile in EN and TR.

## Increment 62 — comparison with a stored baseline, measured on held-out (D05c)

`baseline.py` builds a baseline from 1 to 5 earlier CSV files of the same shape and compares a new file with it. The baseline keeps column names and roles, record counts, the median sampling interval, a freshness limit, empty shares, and per numeric column the mean, standard deviation, median and decile edges with bin counts. It never keeps whole records, but medians and decile edges are values from the data and reveal approximate ranges. A SHA-256 digest over the record is re-checked on every load, so an edited baseline is rejected (the local store sets such a file aside). The comparison reports eight fixed-rule checks: missing, added and retyped columns, sampling-interval change (ratio outside 1/1.5 to 1.5), volume change (outside the reference range ÷1.5 to ×1.5), freshness (lag after an operator-given time above the limit, three intervals by default), empty-share increase above 0.10, and distribution shift (PSI above 0.25 on the baseline's decile bins). Checks that cannot run are listed with a reason, never silently passed, and a `measurements` block gives baseline and current values for passing checks too.

The Data sources page has a bilingual "Compare with a baseline" panel: save a baseline from reference files, compare the selected file, and read status tiles, a PSI bar per numeric column with the 0.25 line, and baseline-versus-current bin shares, each with a text alternative. Files travel as exact bytes, and "as of" is read in the baseline's clock (UTC for time-zone-aware data). Checked in a browser at 375 and 1024 px in English and Turkish.

`baseline_eval.py` measures it on generated series (60 groups; 37 development, 14 validation, 9 held-out). Thresholds were fixed before measuring. One was changed before held-out was scored: an independent review simulated unchanged data and found PSI above 0.25 in about 20% of columns at the original minimum of 50 values. The minimum was raised to 150 from the formula E[PSI] ≈ (bins − 1)(1/n_baseline + 1/n_current), and the report includes a seeded no-change table (mean PSI 0.067 at 150 values, 0 of 1,000 draws above 0.25). Held-out was scored once, at the end (`docs/evaluation/baseline.md`):

- Large mean shift, spread increase, unit change (×10), sampling twice as slow or fast, volume drop and spike, stale data and a null increase: 9/9 cases each, Wilson 95% lower bound 70%.
- Small mean shift (0.25 standard deviations): 3/9 (33%, interval 12–65%). Development showed 11/37 and validation 6/14. This is partly found by design; detection reaches 37/37 at 0.75 standard deviations on development.
- Four clean variants (no change, partial seasonal cycle, jittered timestamps, lag inside the limit): 0/9 cases with any finding each. The largest clean PSI was 0.072.
- Per-check precision was 100% on held-out. Distribution-shift recall was 30/36, all misses being small shifts.

Weaknesses this exposed and reports: a 160-record batch that covers only 1.6 seasonal cycles once produced PSI 0.262 on development, a false shift. Held-out is only 9 groups, so its intervals are wide. Keys from one group are correlated, so per-check intervals are optimistic. PSI is descriptive, not a significance test. Everything is synthetic: one family of generated series with changes chosen by the authors of the checks, no real sensors, no model, no root cause. Capability map: A11 and A20 stay partial, now also anchored to `baseline.compare`. 1096 package tests at 100% branch coverage, 100 local tests and the three browser-script checks pass. Work was planned and executed with subagent-driven development: each of five tasks got an implementer and an independent reviewer, then a whole-branch review led to one fix wave.

## Increment 63 — hypothesis contracts and a bounded probe loop, measured on held-out (F04)

`hypotheses.py` adds versioned JSON-Schema contracts (`data/hypothesis-contracts-v1.json`) for observations, hypotheses, probe results and whole investigations, and a deterministic loop over them. Findings from the baseline comparison and the profile become observations. A fixed catalog of 12 simulated mechanisms turns them into hypotheses, each listing its competitors (the counter-hypotheses): unit change, calibration offset, noise increase, stuck sensor, a real process change, sampling change, partial load, duplicate delivery, delivery delay, source outage, field outage and intermittent loss. Eight probes with thresholds fixed in the spec measure scale and spread ratios, flat runs, interval regularity, time span, freshness lag, duplicate share and empty runs. Each round the loop runs the probe that concerns the most unrefuted hypotheses, then replans on the updated statuses, within a budget of 6 probes. Statuses are only supported, open or refuted. "Real process change" can never be tested from these data, so it stays open. Every record carries the baseline digest, source hash and "as of" time under a trace digest, so an explanation cannot be shown against a different comparison.

The Data sources page gained "List candidate explanations" (EN/TR). It shows the verdict with the fixed statement "Candidate mechanisms consistent with fixed probes on these measurements. Not a root-cause determination.", hypothesis cards with competitors and the measured evidence, and a probe timeline by round. Mechanism descriptions are written as conditionals ("If this were the change: …"). Checked in a browser in English and Turkish at desktop and 375 px.

`hypotheses_eval.py` measures it on 60 fresh groups (30 development, 18 validation, 12 held-out), disjoint from the baseline-comparison corpus. The whole-branch review found that an earlier draft reused that corpus's groups, so held-out would not have been independent; this was fixed before held-out was scored. Held-out was scored once (`docs/evaluation/hypotheses.md`):

- 10 of 11 modelled mechanisms: the injected mechanism was the only supported hypothesis in 12/12 cases each (Wilson lower bound 76%).
- Stuck sensor: always supported (12/12), but calibration offset was also supported in 8/12, so it was the only candidate in just 4/12. Development showed 13/30 and validation 5/18 co-support. A stuck run moves the mean while the spread ratio stays in the offset band.
- Unmodelled sign flip: misattributed to calibration offset in 12/12 with the stop reason "resolved". This follows structurally from the probe rules, so a "resolved" stop does not mean correct.
- Unmodelled amplitude change: misattributed to noise increase in 7/12 (development 22/30, validation 10/18). The rest ended with no supported candidate.
- Clean batches produced no observations (12/12), so false support was never tested.

What this does not show: the catalog and the injections were written by the same authors, so the modelled results measure internal consistency, not diagnosis. Misattribution is measured on two hand-picked changes only. The intervals cover only group-to-group variation of fixed, large injections. The probes assume one mechanism per column at a time. Replanning added nothing measurable on this corpus (at most 3 of 6 probes were ever needed). No model, no live agent, no root cause. Capability map: A24 Counter-Hypothesis, A25 Active Probe Planner and A28 Ranking & Uncertainty are now partial (anchored to `hypotheses.investigate`); A23 stays unavailable. The counts are 9 implemented, 10 partial, 1 unavailable, 1 disabled and 15 planned. 1191 package tests at 100% branch coverage, 103 local tests and the browser-script checks pass. Planned and executed with subagent-driven development: three implementation tasks, a review for each, a whole-branch review and one fix wave.

## Increment 64 — agent runtime for all 36 catalog roles, with a live Agent flow page

`aegisflow_dr.agents` registers all 36 roles of `docs/agent-catalog.json` as contract-bound executors. Tasks and results are validated against `agent-task-v1` and `agent-result-v1`, and a whole run against `agent-run-v1`. An agent reports only one of five outcomes: completed, needs evidence, policy denied, skipped or failed. Most executors wrap the existing deterministic modules. A02, A22, A23, A29 and A30 can call an optional local model through `agents/llm.py`: Ollama on a literal loopback address only, temperature 0, a fixed seed, thinking off and JSON-schema output. Prompts receive a safe context (A34) without raw cell values. Model output is stored as advisory evidence, and the Judge (A27) never accepts it as a finding.

Each case is routed to at most 8 specialists. They run in dependency waves of up to 4, with budgets of 12 model calls, 40,000 tokens and 90 s. Unmet dependencies, deadlines and abandoned threads are handled explicitly, and the run record is sealed with a digest. Tools run in-process or through the local MCP profile, and the Judge review travels over A2A with mutual TLS from an ephemeral CA.

The workbench retains up to 50 run records, written with mode 0600. It streams events by Server-Sent Events, with the session token sent in a header, never in the URL. The bilingual Agent flow page shows the 36 agents by layer, edges labelled with their transport, the timeline, budgets, a detail drawer per agent, a plain-language run summary and a replay at readable speed. The approved local model is `qwen3:4b` (2.5 GB, Apache-2.0, USD 0).

`agents_eval.py` holds the evaluation harness, with expected role sets fixed before measuring. It replays recorded model responses, so CI needs no model. A recorder fix in this increment stops recording when the model stops answering. Previously the recorder wrote such runs as ordinary results: 203 of 420 recorded development and validation cases had been recorded against a stopped model, and they were removed and recorded again. The held-out live measurement is not run yet.

## Increment 65 — Command Center with a live simulated plant

The Overview became the Command Center. `simulation.py` is a seeded, deterministic plant with temperature (a 100 s wave), pressure and flow. Its baseline comes from a 600-reading commissioning period. Seven fault injectors are available: calibration offset, unit ×10, stuck sensor, noise ×3, sampling slowdown, ingestion pause and duplicate burst. A live monitor compares the latest 200 s window with the baseline and profiles it every 15 simulated seconds. It opens one incident per sensor or stream and closes it after two clean checks.

The page shows:
- live charts with the baseline band and detection markers;
- the fault console and the incidents;
- KPIs computed from the plant and the retained run records;
- agent activity.

"Investigate with agents" starts a run on the incident and opens the Agent flow. The plant is labelled as a simulation everywhere.

## Increment 66 — accurate incident evidence, the Incident page and an end-to-end held-out measurement

A measurement showed the weak point of increment 65. The window in which an incident is detected mixes readings from before and after the change, so the probe loop seldom found the injected mechanism there (unit ×10: never). Each incident now estimates its change onset from the readings alone, with `changepoint.py`:
- a single change point in mean and variance;
- for a seasonal sensor, each side also gets its own harmonic of the period learnt at commissioning;
- for stream incidents, the change point is taken on the gaps between arrivals, and a pinned "data stopped" onset is used when data stops.

The incident then collects the first full 200 s window after the onset and freezes it with its digest. Investigations run only on frozen evidence, and the API answers 409 while it is still collecting. Injected faults are shown beside the estimate as simulation ground truth, and a test proves the estimator never reads them.

The new bilingual Incident page (`/incident?id=…`) shows:
- a live lifecycle from detection to the human decision;
- the sensor around the change, with the estimated onset, the injected start, the detection and the evidence window;
- the findings;
- candidate explanations with measured probe values and fixed thresholds;
- the model's advisory suggestion and the Judge counts;
- the evidence with a CSV download.

The measured probe values come from the same deterministic call on the same frozen bytes as the agents' A24. They are shown only when that record's evidence reference matches the run's A24 evidence exactly.

`plant_eval.py` measures the loop end to end: 15 scenarios, 20 plants per split, with development seeds 1–20, validation 21–40 and held-out 41–60. Two changes followed the first validation run and are reported as such: per-segment harmonics, and collection that continues after an incident closes. Held-out was scored once, after an independent review and its fixes (`docs/evaluation/plant.md`):
- **The injected mechanism was the only supported candidate on the frozen evidence** in 13 of 15 scenarios at 90–100%. Investigating the detection window instead gave 0–45%.
- **No scenario ever supported a wrong mechanism.**
- **Change onset:** within ±5 s in 85–100% of cases for every fault except noise on temperature and the duplicate burst.
- **False alarms:** 1 incident in 20 simulated fault-free hours.

Limits reported rather than tuned away:
- Noise on the seasonal temperature sensor is refuted by the fixed marginal spread probe.
- A 30-row duplicate burst stays below the fixed 20% duplicate-share threshold.

Everything is simulated, so these numbers measure internal consistency, not diagnosis on real sensors. There is no root cause and no production connection. The review also fixed:
- a stream pause overriding sensor incidents' evidence;
- a probe-cache race;
- stale wording;
- a gitleaks false positive on a claim-key comparison in `flow.js`, allowlisted by fingerprint;
- stale README and agent-page claims that the roles were planned and no model calls existed.

## Increment 67 — evidence chain, human decision and the incident report

An incident now ends in a verifiable case file (`casefile.py`). A hash chain links five records:
- the plant baseline;
- the frozen evidence window;
- the probe-loop record on it;
- the sealed agent run;
- the human decision.

Each link carries its record's SHA-256 and the previous link's hash. The server recomputes every link from its source on each request:
- evidence bytes against their digest;
- the probe record's trace digest;
- the run record through `verify_record`, plus a check that the run's A24 evidence is exactly that probe record;
- the decision's digest.

The page shows each link as verified, mismatch or missing. Tests change each source in turn and see its link turn to a mismatch. The digests are integrity checks anyone can recompute, not signatures.

After the agent run, a reviewer records one decision: accept a supported candidate as the working explanation, reject the candidates, or ask for more evidence. The decision carries the reviewer's name and a note. The server refuses to accept a candidate the probes do not support on the frozen evidence. Decisions are recorded and never executed. Every version is kept in `incident-decisions.json`, written atomically with mode 0600. A tampered file is set aside on load. Decisions are keyed by the evidence digest, so a plant reset never attaches an old decision to a new incident.

The report page (`/report?incident=…`) prints the whole case to A4 through the browser's "Save as PDF". This keeps Turkish characters, needs no new dependency and costs USD 0. The footer carries the chain head and the case file's content digest.

## Increment 68 — measured quality page and the live-model held-out of the agents

The agents' held-out split (10 groups, 140 cases) was recorded live once with the local model `qwen3:4b`. It was scored once with prompt version 2. The prompt, the role table and the expected specialist sets were fixed before development was scored. Results on held-out:

- **Role selection:** 140/140 exact specialist sets.
- **Model replies:** 400/400 schema-valid.
- **Judge on specialist claims:** 1310/1310 accepted.
- **Replay:** reproduced every live outcome, 140/140.
- **Deterministic loop (A24):** supports only the injected mechanism in 107/110 modelled cases.

The model's suggestion (A23) is weak, and the report and the page say so. It lists the injected mechanism in 90/110 modelled cases, but names it first in only 40/110. Its list is often just the catalog order of the explaining mechanisms. On the two changes outside the catalog it suggests a catalog mechanism every time. Fixing this needs a new prompt version and a fresh corpus. It was not tuned here.

`agents_eval` now scores saved per-case facts (`fixtures/evaluations/agents-cases-v1.json`), so the report renders in a fraction of a second. A test keeps `docs/evaluation/agents.md` in sync with those facts. Another test replays the first case of each split to show the facts match the code. The refactor was checked by rendering the full report through the old and the new path: the two were byte-identical.

The new `/quality` page ("Measured quality") replaces "Check accuracy"; the old `/evidence` address still opens it. It shows the plant, agents, hypothesis-loop, baseline, profiling and CSV-check evaluations from `GET /api/quality` (`aegisflow_dr.quality`). It has a split selector, held-out headline tiles, per-scenario tables and a model-weakness note computed from the API's own numbers. Each rate shows its counts and a Wilson interval, drawn as a bar. The page lists the limits of every evaluation, works in EN and TR, and works at 375 px.

## Increment 69 — polish: mobile, TR/EN, a demo GIF and stale claims corrected

An audit of every page at 375 px in both languages and a full end-to-end run in the browser found and fixed these issues:

- **Incident chart.** On a long or fast run (20×), the readings around the change point dropped out of the plant's 1,200-reading buffer, so the onset fell outside the chart. The readings around the change are now kept when the evidence is frozen, and live readings continue the series only while they still join on. A regression test covers it.
- **Command Center at 375 px.** It scrolled sideways because a screen-reader-only table cannot shrink to 1 px. That table is now inside a clipped box.
- **Turkish percentages.** They now put the sign first (`%87,4`).
- **Singular counts.** A count of one now reads in the singular: "1 finding", not "1 findings" or "finding(s)". The rule (`key.one`) is tested.
- **Turkish terminology.** The Judge is called "Hakem" everywhere in Turkish; some strings used the English "Judge" or "Yargıç".
- **Smaller fixes.** The incident header no longer leaves an empty band. The report summary no longer nests parentheses. The Agent flow title fits plant incidents as well as files.

Statements that were no longer true are corrected:
- the footer;
- the platform panel's "no model has ever been run";
- the Capability map's "no model is configured" for A23. It now says the map covers the CSV workflow, while the agent runtime runs all 36 roles.
- the opening of the README and of the workbench README.

The README opens with a captioned 12-frame demo GIF (`docs/media/aegisflow-demo.gif`, 1.1 MB). It was made from browser screenshots of one real run, assembled with the local Pillow and no new dependency. The run covers fault injection, detection, the frozen evidence, 36 agents, probes, a recorded decision, the verified chain, the report and measured quality.

## Increment 70 — A23 reads qualitative readings (prompt version 3), measured on a fresh corpus

The v1 agents evaluation showed A23's suggestion barely discriminating: 40/110 first choices on held-out, mostly the
catalog order. The cause was its input. Given only check names, five catalog mechanisms explain the same
`distribution_shift`. Trials on v1 development groups showed three things:
- numbers alone did not help the 4B model under constrained decoding;
- thinking mode took about 20 s per call;
- deterministic qualitative readings with written signatures worked.

**What changed.**
- `aegisflow_dr.readings` turns each observation into fixed words from aggregates only: mean scaled by a power of ten,
  shifted or unchanged; spread wider, narrower or unchanged; rows dropped or increased; late data; empty values in one
  contiguous run or scattered.
- Prompt version 3 gives A23 those readings and the signatures, without the catalog list, and asks for a ranking.
- `Case.prompt_version` threads the version through every model call and record. Version 2 stays byte for byte, so the
  committed v1 evaluation replays unchanged.
- `agents_eval` has a protocol per version. v2 uses fresh groups 160 to 199 and its own recording, facts and report.
- The product (Agent flow, plant incidents) uses version 3.

**v2 results** (prompt frozen beforehand; held-out recorded and scored once):

| | Development (26 groups) | Validation (5 groups) | Held-out (9 groups) |
|---|---|---|---|
| A23 first choice is the injected mechanism | 286/286 | 55/55 | 99/99 |

- **Sign flip:** left to `genuine_change` (0 misattributed), while the loop still misattributes it.
- **Seasonal amplitude change:** still misattributed, because it reads like noise.
- **Duplicate delivery:** the model pads its list with two wrong-direction mechanisms, and the Judge rejects those
  claims. The advisory rate is therefore 92.3% rather than 100%.
- **One remediation draft (A29)** timed out on held-out.

Because the readings use the same aggregates and thresholds as the probes, this is correct mapping of documented
signatures, not independent diagnosis. The quality page shows v1 and v2 side by side, with the change in numbers.

## Increment 71 — sensor data consistency analysis

The project is narrowed to one story: a known-good sensor file and a new one in, inconsistencies, candidate
explanations, an advisory AI comment and a PDF out ([design](../superpowers/specs/2026-12-02-sensor-analysis-design.md),
[plan](../superpowers/plans/2026-12-02-sensor-analysis.md)).

- A new page, `/analyze`, opens first. It uses the existing endpoints only (profile, baseline save, compare and
  investigate, agent run); no engine code changed.
- Five committed synthetic examples come from `tools/build_sensor_examples.py` (group 1000, outside every evaluation
  corpus). A test checks that each gives its documented result: unit change, calibration offset, field outage and
  partial load are the only supported candidates for their files, and the healthy file has no finding.
- The AI comment is one agent run on the same files. It waits for a busy runtime within a two-minute bound, and a newer
  analysis drops a late answer.
- The other pages moved under an "Advanced" menu; nothing was removed.

Checked in the browser: the five examples in Turkish and English, desktop and 375 px; a non-CSV file shows the reason
and no earlier result; a file without a column shows the missing column; without "as of" the healthy file reads
"consistent in the checks that ran" and lists freshness as not run; the print view. The model-unavailable state is
covered by a unit test only.

## Increment 72 — a presentation-grade analysis page

The `/analyze` page keeps its engine and endpoints and changes how the result reads
([design](../superpowers/specs/2026-12-02-analysis-premium-design.md)).

- A hero with the promise and a five-step strip (files, comparison, explanations, AI comment, report) that follows the
  live state.
- Drop zones for the reference and the new file; each zone is the label of a real file input, so a click, Enter or
  Space opens the picker. The examples are cards that say what was injected.
- The verdict has four tiles: inconsistencies, checks passed of those run, records and columns (reference → new). The
  digests moved into a "Technical identity" disclosure.
- A health matrix shows every check on every column (OK, changed, not run with its reason, or not applicable), with
  the record-count, sampling and freshness checks above it.
- Each finding has a plain-language headline computed from the finding, before → after numbers, a chart and the best
  supported explanation with the probe measurement behind it. The full candidate cards and the bin chart sit under
  "Technical details".
- The charts are SVG drawn in the page from the chosen files: the new series, the first reference behind it, the
  reference band (mean ± 3 standard deviations), empty cells as a strip under the axis, and a text summary with the
  share of values outside the band. A record-count change is two bars. More than 600 points are reduced to each
  bucket's minimum and maximum, so a spike stays visible. The files are read here only for drawing; every judgement
  still comes from the server's checks.
- The AI card marks each suggestion as also supported by the probes or suggested only by the model, and shows the
  Judge verdict as a badge.
- The printed report gains a cover band, opens every disclosure and uses dark print colours.
- Error messages are stored as string keys, so a language switch translates a shown error.

The pure parts (CSV reading, columns, statistics, downsampling, headlines, the health matrix, the step strip) are
tested in `test_sensor.cjs`, including the headlines and matrix counts for the five examples' real engine output.

Checked in the browser: the five examples and a file with a missing and an added column, in Turkish and English, on
desktop and at 375 px; keyboard focus on the drop zones; the print rules applied on screen. A real drag and drop and the
browser's print dialog were not exercised by the automated checks.

## Increment 73 — one-click start, real files, history and the agent workflow

The analysis became something a person can use day to day. Nothing in the engine's checks or the agents changed.

- **One-click start.** `workbench.py --open` opens the signed-in page. The token rides in the URL fragment, which is
  never sent to the server or in a Referer; the page reads it once, keeps it in memory only and removes it from the
  address bar and history entry. The link is not printed. Pasting the token still works.
- **Real files** (`aegisflow_dr.tabular`, `/api/convert`). Excel `.xlsx` (first sheet, standard library only; dates
  and times become ISO 8601, exponent numbers become plain decimals), text tables separated by commas, semicolons or
  tabs, UTF-8 or Windows Turkish (cp1254), and decimal commas (`12,5`, `1.234,5`), converted only in columns made
  entirely of such numbers. Old `.xls` is refused with a clear message. The reader is bounded (5 MB input, a shared
  30 MB budget for the XML parts it reads, the engine's row, column and size limits) and refuses XML with a document
  type declaration before parsing. An Excel copy of the reference example converts to a byte-identical CSV.
  100% branch coverage.
- **History** (`/saved`, `analysis_store.py`). Every finished analysis is saved in `analyses.json` (owner-only, atomic
  writes, the newest 100, moved aside if unreadable): file names, verdict, per-column mean and state, and the page's
  view (comparison, candidate explanations, health matrix, downsampled chart series), never the raw files. A saved
  analysis reopens with its charts, its model comment and, while the run is still retained, its agent workflow. The
  trend shows one sensor's mean in each analysis with changed ones marked; it describes past results and is not a
  forecast.
- **Agent workflow** (`agentflow.js`). The agents now run for every analysis, also a consistent one. The panel shows,
  live while the run works (a new `activity` list in the run detail) and from the sealed record afterwards, who took
  the job (the Planner), where the Router sent it, and the specialists, explanation, Judge and approval stages.
  Clicking an agent shows why it ran, what it found as plain sentences (45 kinds, from fixed keys; an unknown claim
  reads "recorded an output") and how the Judge treated its claims. Bookkeeping agents are folded away; agents that
  were not needed are listed with the reason.
- **Advanced menu.** Grouped into "Agents" and "Earlier order-data demo", each item with a one-line description.
  Nothing was removed.

Tests: `tests/test_tabular.py`, `apps/local/test_analysis_store.py`, an `activity` check in `test_agent_runs.py`,
`test_agentflow.cjs` and `test_saved.cjs`. Checked in the browser: the one-click link, the five examples with the
agents (each finished within about ten seconds with the local model), a semicolon CSV with decimal commas, reopening a
saved analysis and its agent output, the trend chart, and the history at 375 px. A real `.xlsx` was checked through
`/api/convert` from Python, not by dropping a file in the browser.


## Increment 74 — a reference library and a history export

Two things that save repeated work. The engine and the agents did not change.

- **Reference library** (`reference_store.py`, `/api/references`). After an analysis with uploaded reference files,
  "Keep this reference for next time" saves them under a name (prefilled from the first file). Next time the person
  picks the name instead of finding the files again. The library keeps the converted engine CSV, so a saved Excel
  reference is not converted twice. It lives in `references.json` in the state directory: owner-only, atomic writes,
  moved aside if unreadable, at most 10 sets of up to 5 files of 1 MB each. Saving under an existing name replaces
  that set. Deleting asks first. Unlike the history, the library stores file contents, because that is its purpose;
  they stay on this computer. Examples and reopened analyses cannot be saved as references.
- **History export.** "Download as CSV" on `/saved` writes one row per analysis: time, file, references, verdict,
  findings, records, changed sensors and one mean column per sensor. It is a UTF-8 file with a BOM so that Excel
  opens it as Turkish text. A cell that starts with `=`, `+`, `-`, `@`, a tab or a carriage return gets a leading `'`,
  so that a spreadsheet does not run it as a formula.

Tests: `apps/local/test_reference_store.py` (store and HTTP) and the export in `test_saved.cjs`. Checked in the
browser: save a two-file reference set, pick it in a clean page and analyse a new file against it, delete it, and
download the history CSV. The file was read from the page's Blob, not opened in Excel.

## Increment 75 — folder watching

New files that land in a folder are analysed by themselves. Again, the engine and the agents did not change.

- **How it works** (`watch_store.py`, `GET /api/watch`, `POST /api/watch/start|stop|take`). On the analysis page,
  "Set up folder watching" asks for the folder's full path and a saved reference set. Files already in the folder
  are not analysed, only files that arrive afterwards. While the page is open it checks every five seconds. A file is
  offered once it has stopped changing: the same size and modification time in two checks, and not modified in the
  last two seconds. The page then takes it, analyses it against the reference set exactly as if it had been dropped
  in (the agents and the model comment included), and saves it to the history. Files are taken one at a time. The
  next file waits while an analysis or its agents are still working, or while the person is choosing files by hand.
  Each taken file is marked in `watch.json` (owner-only, atomic), so a reload, a restart or a second tab does not
  analyse it again. A file that changes later counts as new. Watching continues after a restart until it is stopped.
- **What is read.** Only regular files directly in the folder, with the extensions the page accepts (`.csv`, `.tsv`,
  `.txt`, `.xlsx`) and at most the table reader's 5 MB. Subfolders, symbolic links (`O_NOFOLLOW`), hidden files and
  Office lock files (`~$…`) are not read. A file that changed between the check and the read is refused and offered
  again once it settles. A folder with more than 5,000 such files is refused. If the folder disappears or the
  reference set is deleted, the panel says so and pauses.
- **What it is not.** There is no background service: nothing is analysed while no page is open. It does not watch
  subfolders and it does not send anything anywhere.

Tests: `apps/local/test_watch_store.py` covers new-only files, settling, the ignored kinds of file, restart, a file
changed between check and read, the paused states, refusals and the HTTP routes. Checked in the browser: a folder with
one existing file (skipped) and four new files arriving in three batches, including across a page reload. Each was
analysed against the saved reference and saved to the history; then watching was stopped.

## Increment 76 — comparing two analyses

The history can now answer "what changed since last time?". Nothing on the server changed; the comparison is computed
in the page from what was already saved.

- **Pick two.** Each analysis on `/saved` has a "Compare" toggle. After two are picked, a panel opens at the top,
  older on the left. Picking a third replaces the first one picked.
- **What it says.** Both verdicts side by side, then one plain sentence: how many findings are new, how many are gone
  and how many are still there. The findings are listed under "New", "Gone" and "Still there", with the same sentences
  the analysis page uses. A finding is matched by where it came from, its check and its column. If the two analyses
  used different reference files, the panel says that part of the difference may come from the reference.
- **Sensors.** Each sensor's mean before → after with the relative change, and the checks' state when it changed.
  Sensors whose state changed, or whose mean moved by 5% or more, are shown. The rest are folded under "sensors with
  little change". The page states that a moving mean alone is not a finding; the checks decide that.

Tests: `svCompare` in `test_saved.cjs` covers the order, new/gone/kept findings, sensor ordering and the 5% line, a
zero mean, the sentences and the reference warning. Checked in the browser: inconsistent → consistent with the same
reference, a comparison across different references, replacing a pick, focus moving to the panel, and the 375 px
layout.

## Increment 77 — a period summary and a printable history report

The history can now be read, and handed on, for a period. As in increment 76, everything is computed in the page from
what was already saved.

- **Period.** "Today", "Last 7 days", "Last 30 days" or "All" at the top of `/saved`. The choice applies to the
  list, the sensor trend, the CSV download (its file name names the period) and the report. Comparing two analyses
  keeps working across periods.
- **Summary of the period,** in three plain sentences: how many analyses of how many different files, and how many
  found an inconsistency; the sensors marked changed most often (at most five); and how the latest one ended. A thin
  bar shows the share of inconsistent analyses. It is hidden from screen readers, because the first sentence says the
  same.
- **Report.** "Save report as PDF" prints the history with a report header: title, the period with its first and
  last analysis, the time it was generated and the reminder that findings are fixed-rule differences, not causes.
  The summary, an open comparison, the trend and the list follow, in a light print theme. Buttons, period choices and
  the comparison toggles are left out, and the folded sensor list of a comparison is printed open.
- English texts with a count of one now use the singular, for these and the earlier comparison and folder-watching
  sentences.

Tests: `svPeriod` and `svSummary` in `test_saved.cjs` (the calendar day, 7 and 30 days, all; the counts, the sensors,
the latest one and the empty period). Checked in the browser: the four periods with keyboard focus kept on the chosen
one, an empty period (the actions disappear), and the print layout with a comparison open. The print rules were
applied on screen for this check; a real print dialog was not opened.

## Increment 78 — alerts for watched files

Folder watching only helps if the person notices the result, so the watcher can now raise an alert.

- **Desktop notification** (opt-in). While watching, "Show a desktop notification when a watched file is
  inconsistent" asks the browser for permission once. The choice is a preference kept in this browser, like the
  language. When a watched file turns out inconsistent, the notification names the file and the number of
  inconsistencies, with the first finding's sentence. Clicking it brings the page forward on that analysis. Consistent
  files and analyses started by hand raise nothing. If the browser refuses or cannot show notifications, the panel
  says so.
- **Tab title.** While the tab is in the background, its title counts the inconsistent files that arrived, for
  example "(2) Sensor data consistency analysis · AegisFlow". The count clears when the tab is shown again and
  survives repaints in between.
- Nothing leaves the computer: notifications are shown by the browser on this machine.

Tests: `saAlert` in `test_sensor.cjs`. Checked in the browser with `Notification` and `document.hidden` stubbed in the
page (no real permission was granted): turning the option on, a faulty file landing in the watched folder (one
notification with the file and the finding's sentence, "(1)" in the title, kept through a repaint), and the count
clearing when the tab was shown again.

## Increment 79 — a sensor dictionary

Plant columns are often codes such as `TT101_PV`. A person can now give each column a plain name and a unit once.

- **Where.** Under an analysis result, "Sensor names and units" (folded) lists the columns of that file with a name
  and a unit field each. It says how many are named.
- **What it changes.** Only the display. The names, such as "Line 1 pressure (kPa)", are used in the finding
  sentences, the health matrix (with the column name underneath), chart labels, the history's changed sensors, the
  sensor trend, the period summary, the comparison and the reports. The files, the engine's checks, the saved
  analyses and the CSV export keep the column names, so nothing already saved changes meaning.
- **Store** (`label_store.py`, `GET /api/labels`, `POST /api/labels/save`). `labels.json` in the state directory:
  owner-only, atomic writes, moved aside if unreadable. At most 500 sensors; a name has at most 80 characters and a
  unit at most 20. Saving merges the given columns; an entry left empty is removed.

Tests: `apps/local/test_label_store.py` (merge, removal, restart, limits, refusals, HTTP) and `saSensorName` in
`test_sensor.cjs`. Checked in the browser: naming `pressure_kpa` on the unit-error example. The finding sentence
became "Hat 1 basıncı (kPa), referansın yaklaşık 10 katı değer gösteriyor". The matrix, the history chips, the trend
list and the period summary used the name at once.

## Increment 80 — several new files at once

Files often arrive together, for example one per shift. The "new file" zone now takes up to 20 files.

- **How.** Choose or drop several files. The button reads "Analyse 3 files". Every file is checked first (size,
  references), then each is analysed against the same references, one after another, exactly as a single file:
  agents, model comment and saving to the history included. The next file waits until the previous one's agents and
  comment have answered.
- **Progress.** A "Several files" panel lists the files in order: waiting, analysing, or the verdict. At the end it
  says how many had an inconsistency. The latest result stays on the page; any other opens with "Open", and the list
  stays so the rest can be opened too, with "Shown below" moving to the file on screen.
- Changing the inputs ends a batch. Folder watching waits while a batch runs.

Tests: `saBatchCount` in `test_sensor.cjs`. Checked in the browser: three files (consistent, shifted, more shifted)
gave three saved analyses and "2 with an inconsistency". A two-file batch showed that opening an earlier file keeps
the list and moves the marker.

## Increment 81 — the person's verdict on a result

The engine says whether a file is consistent with its references; only a person can say what an inconsistency turned
out to be. A saved analysis can now carry that verdict.

- **Where.** Below the findings and the model comment, a "Your verdict" panel offers three choices (real problem,
  false alarm, being checked) and an optional note of up to 500 characters. It can be updated or removed later. It
  appears for every saved result, new or reopened.
- **Kept apart.** The verdict is stored with the saved analysis (`POST /api/analyses/review`, the time is set by the
  workbench) and never changes the engine's result, the findings or the model comment. Saved histories written before
  this increment load unchanged, without a verdict.
- **History.** Each analysis shows "Your verdict: …" with its note, or "Waiting for your verdict" when it is
  inconsistent and has none. A filter lists only those waiting. The period summary counts the verdicts and the
  inconsistent results still without one; the CSV has `review` and `review_note` columns; the printed analysis and
  history reports include the verdict.

This is the person's own label, not a measure of the engine's accuracy: no rate is computed from it here.

Tests: the store's review, clearing, refusals and loading an older file in `test_analysis_store.py`; the summary,
the waiting filter and the CSV columns in `test_saved.cjs`. Checked in the browser on the existing history (21
analyses, loaded without change): saving with no choice asks for one; "False alarm" with a note was saved, shown in
the verdict note, the history list, the summary ("false alarm 1 … without a verdict: 14"), the filter and the CSV;
the printed view shows it as text; removing it restored "No verdict yet".

## Increment 82 — the whole agent team on a sensor file

Before this increment an analysis used 22 of the 36 agents: fourteen roles waited for inputs that a sensor file never
has (order extracts, logs, CDC streams). A sensor analysis now runs the agent team in a sensor mode
(`AgentContext.team == "sensor"`); the catalog mode and its evaluations are unchanged.

- **Sensor duties** (`aegisflow_dr.sensor_team`, pure and deterministic, run through each role's `sensor_checks`
  tool): A07 acquisition summary, A09 range contract (reference mean ± 6 sd), A12 logger error codes and error words,
  A13 per-sensor impact, A14 the statistics recomputed in an in-memory SQLite table and compared with the profiler,
  A16 records inside a reference file's own time window (re-delivered data), A17 type and role changes, A18 duplicate
  timestamps and empty values, A19 expected against received records from the reference sampling interval, A21
  correlated sensor pairs across the reference files and whether the relation held.
- **Correction on a copy.** A30 turns a supported unit change (divide by a power of ten) or calibration offset
  (subtract the shift) into a proposal; A31 applies it to an in-memory copy and re-runs the comparison; A32 checks that
  the corrected copy introduces no new inconsistency. Nothing is written to the file and nothing is executed: the
  person still decides (A33). Other mechanisms stay manual.
- **Routing.** The router selects up to 16 specialists in a sensor analysis (A10 first, then waves of 8); A06 always
  closes the run with a recovery check. A sensor analysis's A29 uses its own 512-token template (`a29_sensor`): on the
  unit-change example the evaluated 384-token answer was cut off and rejected as invalid output.
- **Shown.** The agent panel says "N of 36 agents worked on this file" and each new claim in plain words (TR/EN).

Measured in the browser with the local model: the unit-change example ran 36 of 36 agents, no claim was rejected by
the Judge, and the sandbox cleared `pressure_kpa` (÷10); the calibration-offset example clears `temp_c` by subtracting
the shift. The healthy example ran 29 of 36: with nothing inconsistent there is nothing to explain or correct.
Without a model, A22, A23 and A29 report that they need it. The synthetic examples have no strongly correlated sensors,
so A21 reports no related pairs there.

Tests: every duty, end-to-end sensor runs, missing inputs, a failed duty recovered before the closing check, routing
and planning in `test_sensor_team.py`; team and reference files in `test_agent_runs.py`. Branch coverage stays 100%.

**No access key.** The page on this computer now takes its session by itself (`GET /api/session`), so nobody types or
pastes a key; `localhost` works as well as `127.0.0.1`. Another site cannot read the session (no CORS header,
`Sec-Fetch-Site` refused when cross-site, Host check against DNS rebinding), and state and changes still need the
session header. Tests in `test_workbench.py`; checked in the browser on a plain `http://localhost:8765` address.

## Increment 83 — the agent office and simpler screens

- **Agent office** (`/office`, `apps/local/office.js`). An isometric office drawn in SVG: the 36 agents at their desks
  in seven rooms (management, data intake, rules and schema, values and consistency, explanation and Judge,
  correction, approval and audit), each coloured by its state in the latest agent run: idle, working (lit and
  moving), done, no input or failed. A team list beside it shows the same states room by room; clicking an agent on
  either shows what it did in plain sentences (the analysis page's claim text). A task bar gives the whole sensor
  team a synthetic example or the last analysed file; the office follows the run live. States come only from the
  run's activity and sealed record.
- **Simpler screens.** The menu is Analysis, Agent office, History, with the rest under Advanced. The analysis,
  office and history pages drop the side panel and the four-cell page guide; the analysis page drops the hero text,
  the step list, hint lines and the limits box on screen (the printed report keeps the limits). The agent panel there
  shows the count and a link to the office instead of the long chip list. The "connected" notice and the session
  button disappear once connected.

Tests: rooms, desks, states and counts in `test_office.cjs` (added to CI). Checked in the browser at 800 and 1440
pixels wide: the unit-change task ran live in the office to 36 of 36; the analysis page links to the same run.

## Increment 84 — one main flow and a result that cannot be over-read

From an outside review: one main flow (choose files → findings → evidence → report), a short menu, the most
important findings first, and wording that cannot be read as "the data is right".

- **Menu.** Analysis, Agent office, History, Quality; Advanced holds the agent flow and the capability map. The earlier
  order-data demo is no longer in the menu (its pages still open by address).
- **Result order.** Verdict with its coverage, then the first three findings (the rest behind "Show N more"), the
  model comment, the person's verdict and the compact agent panel. The check-by-column matrix, the data profile and
  the sensor names are folded sections; printing opens them.
- **Coverage.** Under the tiles: "Whole file checked: N records (no sampling)" (the engine reads the whole file and
  rejects one over its limit rather than sampling it), how many checks ran, and each check that could not run with
  the engine's reason.
- **Wording.** A clean result reads "No inconsistency in the checks that ran", explained as "does not prove the data
  is right". Explanations are "possible explanations … not a proven cause". History uses the same words.

Tests: the coverage helper in `test_sensor.cjs`. Checked in the browser on the missing-rows and healthy examples.

## Increment 85 — an honest verdict

From a second outside review: files with value spikes, `ERR` codes in a number column or shuffled rows matched the
reference in every comparison check, so the top of the page said "no inconsistency in the checks that ran" while the
data profile below listed the problems.

- **In-file problems count.** The verdict now counts the data profile's findings in the new file (outliers, values of
  the wrong type, out-of-order or duplicate timestamps, gaps, level shifts and the rest) next to the differences from
  the reference: "N problems found · 0 differences from the reference · N in the file". Profile findings the
  investigation already turns into findings are not counted twice. Each one gets a card with its first records.
- **Physical limits.** A sensor's name entry takes an optional minimum and maximum; values outside them count as
  problems with their record numbers.
- **What to do.** Every verdict and every card ends with one sentence on what to check next.
- **Agent counts agree.** The capability map now names the code each of the 36 roles runs (agent-runtime executors and
  sensor-team duties included): 17 implemented, 17 partial, 1 needs a model (A23), 1 disabled (A29 outside the sensor
  team), none "planned only".
- **Less on screen.** The side panel and the four-cell page guide are gone from every page; office name tags are larger.
- **Setup.** `--postgres-bindir` is optional (only the legacy order-database scenario needs it). The README starts with
  three steps and says that about ten tests need the protocol extras; [docs/README.md](../README.md) maps the documents.

Tests: the verdict model, de-duplication, next action and limits in `test_sensor.cjs`; limits in
`test_label_store.py`; the optional database in `test_workbench.py`. Checked in the browser with a spike file (1
problem: outliers in `flow_lpm`), an `ERR` file (20 wrong-type values in `temp_c`) and a shuffled file (392 records out
of time order).

Follow-up from a third review of the same branch:

- The model box no longer says "nothing to explain" next to in-file problems: the model reads only differences from
  the reference, and the box says so.
- The 15 roles that lacked limit text on the capability map have it; a test now requires all three texts for all 36
  roles. The "when", "limit" and "code" fields are folded, so the page is shorter.
- A clean result says "these checks raised nothing that blocks the data" instead of "the data can go into the report".
  History counts "no problem in all checks" and "no problem, but some checks could not run" separately. The sensor
  dictionary says that limits add a check.
- One problem seen by several checks is one card: an in-file problem on the same column whose records mostly match an
  earlier card is listed on that card ("the same records also tripped …") and counted once. Eight negative flow
  readings with a minimum of 0 now give 1 problem, not 3.
- Spike, level-shift, flatline and limit cards show the column's line chart. Limits are offered only for number
  columns. The check-time field says what happens when it is empty.
- **Sensitivity.** Sensitive / normal / loose sets the profile's jump threshold to 3.5 / 4.5 / 6 robust standard
  deviations (`X-Sensitivity` on `/api/profile`). Normal is the evaluated default and calls the code exactly as before.
- Quality moved under Advanced.

Not done: a run on a public real sensor dataset (needs a download, which needs the owner's approval).

## Increment 86 — a first trial on real sensor data

The owner approved downloading the public UCI Air Quality dataset: one year of hourly readings from a road-side air
quality device, 1.5 MB, research use. Months of it were analysed against a spring reference; the data stays outside
the repository. Write-up: [real-data-uci-air-quality.md](../evaluation/real-data-uci-air-quality.md).

The trial found the dataset's own faults:
- the NMHC analyser that gave nothing in November;
- the April outages;
- the `-200` gaps.

It also showed a weakness: real hourly data has traffic peaks and weather fronts, so the reference month itself had
about twenty spike and level-shift groups. They were counted as problems in every new month and buried the real
faults.

- **Spikes and shifts against the reference.** The references are profiled at the same sensitivity. A column's spikes
  or shifts count only when the new file has them more than twice as often per record as the reference (plus 0.2 %).
  The others are named under the verdict as not counted. November went from 36 problems to 14, April from 32 to 13.
  The synthetic examples are unchanged.
- **A dead analyser is one card.** A constant column folds the same column's limit breach into its card.

Tests: reference rates, the not-counted rule and the constant-column grouping in `test_sensor.cjs`. Checked in the
browser on the spike file (still 1 problem).

Follow-up from a fourth review:

- **Sensitive raised too many false alarms.** On 30 generated healthy pairs it flagged 14; on 100 more it flagged 52.
  A sweep of the threshold:

  | Threshold | False alarms (30) | False alarms (100) |
  | --- | --- | --- |
  | 3.5 | 14 | 52 |
  | 4.0 | 4 | 11 |
  | 4.25 | 2 | 3 |
  | 4.5 (normal) | 0 | 1 |

  Sensitive is now 4.25. On 30 files with a +5 spike in the flow column it still finds 9, against 6 for normal. The hint
  under the choice gives the measured rates.
- **Neighbouring records.** A level shift names the first record after a jump. When a flatline run starts the file, that
  record sits just after the run, so the two stayed separate cards. Grouping now counts a record and its neighbours as
  the same.
- **Shorter pages.** Each Quality evaluation and the limits list are folded; the contents links open them. Quality went
  from about 1,900 to about 500 words on screen, and the agent flow's explainer is folded.
- **History pages.** The history list shows 20 analyses at a time, with "Show 20 more".


## Increment 87 — spike size, planted faults on real data, shorter demo

A fifth review found that large spikes could pass:
- **Setup.** The reference had four small flow spikes. The new file had eight spikes of 500 on a flow of about 5.
- **Result.** It came out "no inconsistency", because only spike frequency was compared with the reference.

Changes:

- **Spike size.**
  - The profile records each spike and level-shift group's largest size (`peak`, in the column's units).
  - A group is left uncounted only when it is no more frequent **and** at most twice as large as the reference's.
  - Views saved earlier are judged by frequency, as when they were saved.
  - The 500 file now gives "inconsistent" (acceptance test in `test_sensor.cjs`).
- **Honest clean verdict.** When something was left uncounted, the verdict no longer says no check found anything. It
  says what was found and why it does not count.
- **Dirty reference.** When the reference itself has spikes or level shifts, the page names those columns and asks to
  check the reference.
- **Folder watching.** Its explanations were hidden by a style rule, so the box looked empty. They are shown again.
- **Shorter demo.**
  - The agent office moved under **Advanced**.
  - The capability map opens on its counts, with the components and the 36 roles folded: about 1,500 → 50 words.
- **Planted faults on real data.** Faults were planted into UCI Air Quality in 26 two-week pairs. At normal it found
  104 of 120 planted faults, and 16 of 20 spikes (10 without the size comparison). All 26 unmodified pairs still
  reported differences (median 14). Details are in the [trial](../evaluation/real-data-uci-air-quality.md).
- **Documents.** Increments 1–45 and two early reviews moved to [`docs/archive/`](../archive/). The order and
  PostgreSQL work is described in the README as extra work outside the sensor topic.

## Increment 88 — problems apart from changes to review, honest rule text, shorter pages

A sixth review asked for fewer alarms on real data, without hiding anything.

- **Measured first.** On the 26 unmodified UCI pairs, 286 of the 368 cards were distribution shifts (132), spikes (88)
  and level shifts (66).
  - The result page now lists definite problems under **Problems**: missing or wrong-type values, repeated records,
    limits, stuck or constant sensors, column and row changes.
  - Distribution shifts, level shifts and spikes go under a folded **Changes to review**.
  - A change stays a problem when the same records break a definite check, or when a fixed probe supports a fault
    mechanism (the unit-error and calibration examples stay problems).
  - The title gives both numbers, for example "3 problems · 10 changes to review".
  - Per unmodified pair: problems median 3, changes median 10.
  - No threshold changed. Planted faults found: still 104 / 120, with 106 at sensitive and 108 at loose.
- **"What to do next"** speaks about the first definite problem.
- **Dirty reference text.**
  - The not-counted list now gives both files' numbers ("reference 4 in 720 records, new file 8 in 720 records") and
    the largest sizes.
  - The rule is stated as it is: up to twice as often plus 0.2 % of the records, and up to twice as large.
  - When anything is left uncounted, the title ends with "check the reference".
  - No sentence says "as often" any more (tested in TR and EN).
- **Agent flow.** Only the status strip stays open. The run form is folded once a run is shown; the story, diagram,
  timeline and results are folded. With a run shown, about 900 → 50 words.
- **History.** The summary has at most three short lines: counts with verdicts, the three sensors changed most often,
  the latest analysis.
- **Thesis.** [Results in one page](../evaluation/thesis-summary.md) collects the measured numbers. The 30 generated
  healthy pairs were re-measured: sensitive 2 / 30 (both changes to review, 0 definite problems), normal 0 / 30,
  loose 0 / 30.

## Increment 89 — severe spikes and shifts are problems

A seventh review found a gap. Spikes of 500 on a flow of about 5 showed as "No definite problem · 1 change to review".
On real data, only 4 of the 16 planted spikes found and 4 of the 18 unit errors found were under "Problems".

- **Rule.** A spike or level-shift group whose largest jump exceeds the reference column's whole observed range
  (max − min) is a problem. Such a group is also never left uncounted as "the reference has them too". Reference
  ranges are kept with the reference rates; views saved before them are judged as when saved.
- **Threshold 1, measured** at normal on the 26 UCI fortnight pairs:

  | Groups | Largest jump ÷ reference range |
  | --- | --- |
  | Unmodified spike groups | at most 0.94 |
  | Unmodified level shifts | at most 0.96, except one at 1.55 |
  | Planted spikes found | at least 1.12 |
  | Planted unit-error jumps | at least 2.97 |

- **Results (normal).**

  | | Before | After |
  | --- | --- | --- |
  | 500 flow spike | change to review | "1 problem found" (checked in the browser) |
  | Planted spikes under "Problems" | 4 of 16 | 16 of 16 |
  | Planted unit errors under "Problems" | 4 of 18 | 17 of 18 |
  | All planted faults under "Problems" | 68 of 104 | 93 of 104 |
  | Planted faults found | 104 / 120 | 104 / 120 (also 106 sensitive, 108 loose) |
  | Unmodified pairs: problem median (largest) | 3 (14) | 3 (16) |
  | Unmodified pairs: problem cards over 26 pairs | 115 | 118 |
  | 30 healthy generated pairs: problems | — | 0 at every sensitivity |

- **Title.** With only changes, the title says "N changes need review" ("İncelenmesi gereken N değişim var"), never
  "no definite problem".
- **Documents.** The thesis summary and the UCI trial hold only numbers re-measured with this code. This includes the
  monthly comparisons: November 8 problems and 9 changes, April 4 and 9.

## Increment 90 — a five-minute demo for the presentation

No rule, threshold or screen changed.

- **Demo.** [docs/demo.md](../demo.md) (in Turkish) is one five-minute scenario: setup, the clicks and the result
  the page showed when run on 2026-12-04 with an empty state folder.
- **Data.** Synthetic only. The reference is the existing `apps/local/examples/reference.csv`. The new file
  `docs/demo/sentetik_yeni_dosya.csv` is the generated `healthy.csv` with every `pressure_kpa` ×10 and three large
  `flow_lpm` spikes, written by `tools/build_demo_file.py`; `apps/local/test_demo_file.py` checks that the committed
  file matches the tool and that the unit change is the supported explanation.
- **Seen on screen.** "2 problems found" (1 difference from the reference, 1 in the file), the unit change as the best
  supported explanation (median ratio 9.988), 3 isolated `flow_lpm` spikes at records 81, 171 and 311, no changes to
  review, and 36 of 36 agents at work.
- **Limits.** The demo lists five limits taken from `docs/evaluation` only.
- **Setup.** The README install command was checked in a new virtual environment (Python 3.14.6).

## Increment 91 — final round: severe distribution shifts, the page's words, a shorter menu

Each item was reproduced before it was changed.

- **Distribution shifts larger than the reference's range are problems.** Before, a shift whose mean moved more than
  the reference column's whole range (columns swapped, a column halved) stayed a change to review. The size rule of
  increment 89 now applies to distribution shifts too, with the same threshold of 1. On the 26 real fortnight pairs
  the 132 unmodified shifts measured at most 0.96, and planted unit errors 1.03 to 4.21. Measured before and after
  (the trial tool now reports `shift_sizes`):

  | | Before | After |
  | --- | --- | --- |
  | Planted unit-error shifts that were only changes to review | 12 of 12 | 0 of 12 |
  | Planted faults found (normal · sensitive · loose) | 104 · 106 · 108 | 104 · 106 · 108 |
  | Of these under "Problems" | 93 · 94 · 95 | 93 · 94 · 95 |
  | Unmodified pairs: problem median (largest), normal | 3 (16) | 3 (16) |
  | 30 healthy generated pairs with a finding (normal · sensitive · loose) | 0 · 2 · 0 | 0 · 2 · 0 |

- **Consistent words.** The text of "Changes to review" now says what was measured, and says so only when every card's
  size could be compared with the reference's range. With only changes, the first tile reads "Changes to review" and
  neither it nor the summary says "problem". The line under the title counts "findings". The history uses the same
  titles, and its latest-analysis line keeps problems and changes apart.
- **Turkish rejections.** Row, column, size and empty-file rejections are shown in the page's language. A test makes
  the engine raise each one and checks that the page has a translation for it.
- **Limits under the upload area.** 20,000 rows, 40 columns, 1 MB as CSV, 5 MB as uploaded. The limits were not
  changed. Their cost was measured (engine steps of one analysis, two four-column files):

  | Rows | Engine time | Peak memory added |
  | --- | --- | --- |
  | 20,000 | 0.6 s | 34 MB |
  | 50,000 | 1.4 s | 82 MB |
  | 100,000 | 2.7 s | 153 MB |
  | 200,000 | 5.9 s | 312 MB |
  | 500,000 | 16.1 s | 687 MB |

- **Possible error codes.** A repeated -999, -9999 or 9999 is named on its column's card as a possible error code,
  never as a verdict.
- **No common column.** A file with no data column in common with the reference gets one message, "The file's
  structure does not match the reference", on the page and in the history.
- **Menu.** Analysis, History, Agent office and Quality. The order-CSV pages, the command centre and the capability
  map are hidden, not deleted: their addresses open the analysis page. The agent flow, incident and report pages stay
  reachable because other pages link to them. The order sidebar is hidden on the pages the menu keeps.
- **Documents.** The README is five sections (goal, setup, demo, results, limits) with a screenshot of the analysis
  page instead of the plant GIF. `docs/README.md` names five documents for the thesis. The demo records the run with
  the local model unreachable: "Model cevap vermedi", 34 of 36 agents. The thesis summary opens with the rule-based
  core, the advisory model and the unknown precision on real data.

## Increment 92 — larger files (2026-12-05)

The user approved raising the upload limits after the cost measured in increment 91.

- **New limits.** Each file may have at most 100,000 data rows (was 20,000) and 5 MB once converted to CSV (was 1 MB).
  40 columns and 5 MB as uploaded are unchanged.
- **The same limits everywhere.** The engine (`profiling.MAX_ROWS`, `profiling.MAX_BYTES`), the text under the upload
  area, the workbench's request caps (profile, compare, investigate, baseline save, reference library, agent run) and
  the agent run's and reference library's file checks. The order-data tool keeps its own 1 MB and 10,000-row limits,
  and so does an agent run on order data.
- **Measured on the analysis page** (2026-12-05, a fresh state folder, the local model on). Generated files; the new
  file has a ×10 unit error in its second half. "Result" is from the click to the verdict; "agent workflow" is the run's
  own duration, local model included; memory is the workbench process's peak resident size, sampled every 0.2 s.

  | Files | Result | Agent workflow | Workbench peak memory | Page memory (JS heap) |
  | --- | --- | --- | --- | --- |
  | 1 reference + new file, 100,000 rows × 4 columns (3.8 MB each) | 3.7 s | 16.9 s | 406 MB | 117 MB |
  | 5 references + new file, 100,000 rows × 4 columns | 8.5 s | 16.2 s | 723 MB | 310 MB |
  | 5 references + new file, 23,192 rows × 40 columns (5.0 MB each) | 17.3 s | 30.3 s | 835 MB | 251 MB |
  | Same data as the first row at 400 rows | 0.06 s | 4.0 s | — | — |

  - Every run gave "3 problems found" and was saved to the history (at most 53 KB per saved analysis).
  - 34 of 36 agents took part in every run, including the 400-row one: A31 and A32 are skipped because no correction
    is proposed for a unit error in half of a file, not because of the file's size.
  - Saving the five 100,000-row references in the reference library took 0.13 s; the library file was 25 MB. At its
    limit (10 sets of five 5 MB files) the library file could reach about 333 MB.
- **Healthy files.** One generated healthy pair (same generator, no fault) gave no finding at 20,000 rows and none at
  100,000 rows. Only this one pair was tried at 100,000 rows.
- **Tests.** The tests that named the old limits now name the new ones, and the converted-size rejection is made with
  a real file under the upload limit that grows past 5 MB when converted. The engine's noise-only test built its files
  from the row limit; it keeps its 20,000-row sample and its bound of 6 flagged values. At 100,000 rows the same three
  noise files gave 9 flagged values in 600,000 (0.0015 %).

## Increment 93 — closing round (2026-12-05)

The last code round. Every item was first reproduced; nothing was added as a new feature, agent or page.

- **False level shift (A1).** A level shift must now also move the level: the median of the 5 records after the jump
  differs from the median of the 5 before it by at least half the jump, in the jump's direction (`STEP_WINDOW`,
  `STEP_KEEP` in `profiling.py`). The reported case, a swing that came back to the same level, no longer shows one.
  Re-measured with the rule (details in [thesis-summary.md](../evaluation/thesis-summary.md), section 5):
  - profiling, development split: false level shifts on small-spike series 1 / 31 → 0 / 31;
  - simulated plant: false alarms in 20 fault-free hours 5 / 6 / 1 → 1 / 3 / 0 (development / validation / held-out);
    noise on `temp_c` opened an incident less often, 18 / 17 / 15 → 16 / 16 / 14 of 20. The plant cases and report
    were regenerated;
  - real data (UCI Air Quality): planted faults found at normal 104 (93) → 106 (93) of 120; sensitive 107 (95), loose
    109 (96); unmodified pairs still all have findings, problems median 3 (largest 16 → 15).
  - Held-out had been looked at before; its rows are not a first look for this rule.
- **PDF (A2, B5).** In print, the analysis and history pages have no dark fills, so text is readable with background
  graphics on or off; chart legend keys keep their colour. The decision buttons, the note box and the agent list are
  left out; the saved decision stays. The browser's own print command gets the same version.
- **No check time (B4).** Freshness shows as "optional, not done" in the coverage box, the tile and the technical
  table, and a clean result reads "No inconsistency found". Any other check that cannot run is unchanged.
- **Chance warnings in long healthy files (B3).** `tools/pure_noise_trial.py` profiles 40 seeded pure-noise files (a
  time column and one value column) per length. Files with a finding at normal: 0, 6, 21 and 22 of 40 at 1,000,
  20,000, 90,000 and 100,000 rows; all are spikes. Before the persistence rule: 0, 7, 25 and 25. The threshold was not
  changed. The numbers are in the limits sections of the README, the thesis summary and the demo.
- **Quality page (B6, B7).** It opens with the real-data result, read from the committed report: 106 of 120 planted
  faults found (93 under "Problems"), 0 of 26 unmodified pairs clean, precision unknown. The simulated and synthetic
  sections and the retrieval measurements are folded. The order-file checks are labelled "not sensor analysis" and
  left out of the section links.
- **Model limits in the documents (C8–C10).** The core is rule-based and the model only suggests; small and slow
  shifts may appear only as changes; on real data precision is unknown and the reference decides the result. All three
  are in the README, the thesis summary and the demo; the last two also in the real-data report.
- **Demo re-checked on screen (D11).** docs/demo.md was run again from an empty state folder with the local model on
  and off. Everything matched except the coverage line, now "13 kontrolün hepsi çalıştı." and "Güncellik kontrolü:
  isteğe bağlı, yapılmadı"; the section was updated to what the screen showed, with the PDF content added.
- **Tests.** New or updated tests for the persistence rule (including a mutant), the print rules and print event, the
  optional freshness state, the pure-noise tool, the real-data card and the quality page's real-data panel and links.

## Increment 94 — damaged Excel files get a clear refusal (2026-12-05)

Found in a security review of the whole repository; no other code changed.

- **The problem.** A damaged or unusual `.xlsx` (a bad CRC, damaged deflate, bzip2 or LZMA data, an entry marked
  encrypted, an unknown compression method, a directory offset past the data, a file name that is not UTF-8) raised a
  raw error inside the converter. The workbench closed the connection without an answer, the page showed the browser's
  "Failed to fetch" in English, and the server console printed a traceback. The server itself kept running.
- **The fix.** `tabular.py` turns these errors, while the archive is opened or a part is read, into the existing
  refusal "The file is not a valid .xlsx workbook". The page translates it like the other file rejections: "Dosya
  reddedildi: dosya okunabilir bir Excel (.xlsx) çalışma kitabı değil; bozuk olabilir."
- **Measured.** Before the fix, 13,099 of 20,000 randomly damaged workbooks let a raw error escape (8 kinds). After it,
  0 of 60,000 (three seeds of 20,000) did; every one was converted or refused with a message. The four damaged files
  from the review now get a 422 with the message, and a valid workbook still converts. Checked on the page in Turkish
  and English.
- **Tests.** One damaged workbook per error kind in `tests/test_tabular.py`; the HTTP answer in
  `apps/local/test_analysis_store.py`; the translation in `apps/local/test_rejections.py` and `test_strings.cjs`.

## Increment 95 — buyer review, small items A1–A5 (2026-12-06)

A reviewer looked at the tool as a buyer and listed five small items to fix before the thesis; each was reproduced first.
The larger requests (B–E) are written up as future work in
[thesis-summary.md](../evaluation/thesis-summary.md), section 6; none was built.

- **A1, quality page without the real-data result.** Installed as the README says, the package runs from
  site-packages, where `docs/` and `fixtures/` are not beside it. The quality page then marked the real-data trial and
  the saved plant and agent runs as unavailable (reproduced with the package installed outside the checkout). The
  workbench now passes its own checkout to `quality.summary`; installed, all seven cards and the real-data trial show.
- **A2, the history card's delete button** was a 15 px wide text link (no side padding) at the card's edge; its text was
  not cut. It is now a 44 × 44 px target at 1366 px width.
- **A3, the quality page opened on the agents and order files** when the real-data card was missing. The title and the
  first sentence of the evaluations part now name the sensor analysis and the three evaluations it uses (profiling, the
  baseline comparison, the hypothesis loop; the analysis page calls all three), in English and Turkish.
- **A4, CSV export.** Cells starting with = + - @ were already guarded; sensor names in the header follow "mean:", so
  they never start a cell. What was open: a part after ";" (in a note, a file or a sensor name) was not guarded, and a
  spreadsheet with ";" as its list separator, as with Turkish settings, can start a new cell there. That part is now
  guarded too. Not tried in Excel itself.
- **A5, a long result.** A synthetic file with four problems and one change gave a result of 4,263 px and 571 words at
  1366 × 768 (the reviewer measured about 4,300 px and 620 words). Each card now shows what changed, its numbers and what
  to do; its chart and likely explanation fold under one line ("Grafik ve olası açıklama" / "Grafik"), and printing
  opens them. Same file: 2,505 px and 326 words; the findings panel went from 2,531 px to 774 px. After an analysis the
  first screen shows the summary; the findings list starts just below it. The demo was re-run with the same file.
- **Tests.** An installed-package run of the quality page (`apps/local/test_installed_quality.py`), the checkout root in
  `tests/test_quality_summary.py` and `test_workbench.py`; the delete button size, the CSV guard after ";", the quality
  title and intro, and the card fold (with its print rule) in the node tests.


## Increment 96 — final buyer review, small items A1–A6 (2026-12-06)

A final review of the same kind (main `371662d`) listed six small items; each was reproduced first, in the browser on a
synthetic file. Its larger points are added to [thesis-summary.md](../evaluation/thesis-summary.md), section 6; none was
built. No storage format changed.

- **A1, an error code in the first record made a level shift.** A file with 9999 at records 1, 51, 101, … gave
  "2 sorun bulundu": the spikes, and "the signal jumps to a new level" at record 2 (the first value cannot be a spike, so
  the jump back from 9999 read as a new level). A step into or out of a recognised code (-999, -9999 or 9999, repeated)
  now leaves the level shift, and a level shift left with no step is dropped; the spikes card still names the code. Same
  file: "1 sorun bulundu". Real steps elsewhere in the same column stay, with their own size.
- **A2, a flat run of -999 got "check whether the sensor was stuck".** When every flat run in the column is a recognised
  code, the advice now reads "The device may write this value for "no reading"; remove these records from the
  analysis." A flat run of a real value keeps the old advice (checked on the page with both files).
- **A3, the history trend joined different references.** For pressure_kpa it drew 8 analyses made against different
  reference files on one axis. It now draws the analyses against the reference used most often (on a tie, the one used
  last) and says above the chart how many it leaves out: 5 drawn, 3 left out on the same history.
- **A4, a file whose structure did not match the reference** showed in the history as a problem waiting for a verdict,
  with its own columns as "changed sensors". It now has its own state, "Karşılaştırılamadı" / "Could not be compared":
  an information mark, no verdict awaited (the result page shows no decision form for it), no changed sensors, not in the
  sensor list or the trend, `not_compared` in the CSV, and its own count in the history summary. The lists of several
  files at once and of the watched folder showed it as "7 sorun bulundu" too (reproduced with a batch of two files); they
  now say "Karşılaştırılamadı" and count it apart.
- **A5, two wordings for a clean result.** The history said "Çalışan kontrollerde bulgu yok" where the result says
  "Tutarsızlık bulunmadı". The history card and the summary's latest line now use the result's words, in both languages.
- **A6, the quality page** still opened the simulated-data part (introduction, headline tiles, contents). Below the
  real-data trial that part is now one closed fold that names what it holds; the split picker keeps it open. At
  1024 × 768 the page is 673 px tall closed and 2,377 px open (the earlier layout plus the fold's line).
- **Tests.** Node tests for the code records, the dropped steps (with the A1 file end to end through the result model),
  the flat-run advice, the missing decision form, the uncompared state in the history, summary, CSV and file lists, the
  trend's reference, the shared wording, and the quality fold. Each new test fails on main `371662d`.

## Increment 97 — the spike threshold grows with the file length (2026-12-13)

The first of four improvements chosen from the literature review (Bonferroni correction for the many values tested).
The problem was reproduced first: `tools/pure_noise_trial.py` gave 0, 6, 21 and 22 of 40 files with a finding at
1,000, 20,000, 90,000 and 100,000 rows, as documented.

- **Rule.** `profiling.threshold(k, tested)`: the spike and level-shift threshold is the sensitivity's own value, but
  never below the two-sided Bonferroni bound Φ⁻¹(1 − α / 2n) for the n values tested, with α = `FAMILY_ALPHA` = 0.05
  per column and check. It starts to matter above about 7,400 values at normal and 2,300 at sensitive; at loose
  (6.0) it never does below the row limit. The finding's `k` now shows the threshold used.
- **Measured.** Pure noise at normal: 0, 2, 3 and 3 of 40 files with a finding (all spikes). Real-data trial re-run at
  all three sensitivities: unchanged (106 / 107 / 109 of 120 found; 93 / 95 / 96 under "Problems"), since its windows
  have 336 records. The committed synthetic, baseline and plant reports did not change.
- **Profiling report.** The K sweep shows K alone, as when K was chosen (the bound is off inside the sweep); a new
  sentence says the bound is 3.76 for the report's 300-record series, so its other numbers are unchanged.
- **Documents.** README (EN), demo (TR) and the thesis summary, sections 4 and 6.
- **Tests.** Threshold values at each sensitivity and length, the same jump counted in a 1,000-value column and not in
  a 19,999-value one, a 10-standard-deviation spike still found in a 50,000-value series, the documented 20,000-row
  noise count, and the oversensitive-check mutant now replacing the threshold itself.

## Increment 98 — fault-size curve on real data (2026-12-13)

The third of four improvements chosen from the literature review: one planted size per fault says little (Wu and
Keogh, 2022), so each kind is now also measured at several sizes. No product code changed.

- **Tool.** `tools/fault_size_curve.cjs` plants spikes (3, 5, 7, 10 sd), calibration offsets (0.5, 1, 2, 3 sd) and unit
  errors (× 1.5, 2, 5, 10) on the same column and places per pair, through the running workbench and the page's own
  result logic. `tools/real_data_fault_trial.cjs` was split into reusable parts for it (`client`, `keys`, `verdict`,
  sizes on the planting functions); its own output is byte-for-byte the same as before (checked with a re-run).
- **Measured.** [fault-size-curve.md](../evaluation/fault-size-curve.md). Found: spikes 13 / 14 / 16 / 16 of 20,
  offsets 5 / 8 / 14 / 15, unit errors 14 / 19 / 20 / 20. Under "Problems": 2 / 9 / 15 / 16, 2 / 2 / 5 / 0 and
  4 / 10 / 20 / 20.
- **Finding.** A larger partial offset is less often a problem: the spread-ratio probe reads the extra spread of an
  offset over half the file as noise. Checked case by case on the five pairs concerned; not changed here.
- **Documents.** The report, the thesis summary (section 2, EN) and the demo (TR).
- **Tests.** `tools/test_fault_size_curve.cjs` (Wilson values equal to the Python function, the same places at every
  size, planted sizes, counting, `verdict`); added to CI. It fails on main, whose planting functions take no size.

## Increment 99 — AegisFlow against two simple methods (2026-12-13)

The fourth of four improvements chosen from the literature review: simple methods are strong baselines (Sarfraz et
al., 2024), so AegisFlow is compared with two of them on the same data. No product code changed. Precision on
labelled public data (also suggested) would need another download and was not done.

- **Tool.** `tools/baseline_methods.cjs` replays the real-data trial's plantings (same seed and order) and judges four
  methods with one per-column rule: a range check, a three-sigma check, AegisFlow with any card, and AegisFlow's problem
  cards. It also re-checks the trial's own rule on the same plantings (106 of 120, as documented).
- **Measured.** [baseline-methods.md](../evaluation/baseline-methods.md). Found of 120: 10, 29, 58 and 90. Columns
  flagged per unmodified pair (median of 13): 10, 7, 10 and 3. Three sigma finds more calibration offsets than the
  problem group (9 against 3 of 20).
- **Documents.** The report, the thesis summary (section 2, EN) and the demo (TR).
- **Tests.** `tools/test_baseline_methods.cjs` (both simple rules at their bounds, empty cells, AegisFlow's two flag
  sets, the counting rule, the summary); added to CI.

## Increment 100 — sensor card: the expected sampling interval (2026-12-13)

Chosen from the literature review: a schema per sensor, as in data validation for machine learning (Breck et al.,
2019). The sensor dictionary already kept a plain name, a unit and physical limits per column; the time column now also
takes the expected sampling interval in seconds, and the panel is called the sensor card.

- **Check.** `saIntervalHits` (apps/local/sensor.js) takes the positive steps between readable timestamps. When their
  median is more than 10 % away from the card's interval, the file gets a problem card "readings every 60 s instead of
  every 30 s (399 steps off)" with the first records whose step is off. A few long gaps do not move the median; the
  profile's gap check covers those. Unreadable, empty, repeated and backward timestamps are skipped.
- **Why it adds something.** The comparison judges the new file against the reference; a reference sampled at the same
  wrong interval hides the fault. The card holds what the engineer knows about the sensor.
- **Store.** `labels.json` entries accept `interval` (seconds, above 0, at most a year); the editor shows it on the time
  column's row instead of the limits.
- **Seen on screen.** The healthy example with 30 s on `ts`: one problem card as above; with the field empty again, clean.
- **Tests.** `test_label_store.py` (accepted and refused intervals), `test_sensor.cjs` (tolerance bounds, long gaps,
  messy timestamps, no card, the model and the advice key).

## Increment 101 — what the local model adds (2026-12-13)

Chosen from the literature review: a reviewer will ask what the model is for. Model-based judges have known biases
(Zheng et al., 2023) and multi-agent systems fail in recognisable ways (Cemri et al., 2025), so the model's share is
measured instead of described. No product code changed.

- **Tool.** `tools/model_contribution.py` runs the 560 cases of the v2 agent corpus twice: with the recorded
  `qwen3:4b` answers (replayed by request hash, no model needed) and with the model unreachable.
- **Measured.** [model-contribution.md](../evaluation/model-contribution.md). The specialists' and the loop's claims,
  with the Judge's verdicts on them, are the same in 560 of 560 cases; only the approval request for the model's
  remediation draft differs (559 cases; the one other case had a recorded timeout). The Judge kept 960 of A23's 1,040
  claims as advice, rejected 80 and accepted none. A23's first choice is right in all 426 cases the loop settled alone
  and in the 14 stuck-sensor cases where the loop also supported a calibration offset. Agreement with users' decisions
  is not measured (no decisions by people in the corpus).
- **Documents.** The report, the evaluation index, the thesis summary (section 6), the README limits and the demo (TR).
- **Tests.** `tests/test_model_contribution.py`: one group replayed both ways matches the documented pattern; a changed
  rule claim or verdict is noticed; the summary's split by the loop.

## Increment 102 — a saved analysis as W3C PROV-JSON (2026-12-13)

Chosen from the literature review: the tool already kept file hashes and a sealed investigation trace; exporting them in
the W3C provenance model (PROV-DM, Moreau and Missier, 2013) in its JSON form lets someone check a result without the
tool.

- **Export.** `apps/local/provenance.py` turns one saved analysis into a PROV-JSON document. The analysis is an activity
  that used the new file and the reference, was associated with the AegisFlow software (its engine names) and generated
  the result (state, findings, problems, records, investigation trace hash). The reference is derived from the reference
  files when their SHA-256 were saved. A model comment is an entity attributed to the local model (its state only, not its
  words); a person's verdict is generated by a review activity and attributed to the person. No file contents, host or
  user names.
- **Where.** `GET /api/analyses/<id>/prov` (same access key as the rest); a "Provenance (PROV-JSON)" button on each
  history row downloads it. New analyses save the reference files' SHA-256 (`refDigests` in the saved view); older ones
  name the reference by its digest only.
- **Seen on screen.** After the unit-error example the document's `unit_error.csv` and `reference.csv` hashes equalled
  `shasum -a 256` of the example files.
- **Tests.** `apps/local/test_provenance.py`: PROV-JSON sections only, every relation joins declared nodes, every prefix
  declared, typed times; reference files, comment and verdict; a view without hashes; the endpoint (200, 404, 403). The
  document was not checked with a PROV library (none is installed).

## Increment 103 — enterprise look and a simpler analysis form (2026-12-20)

The owner found the page cluttered and too close to an "AI dashboard" template, and supplied a design guideline
(Executive Graphite / Swiss Corporate). This increment applies it to the existing pages without changing what the
engine checks.

- **Tokens.** One light palette in `:root` of `apps/local/style.css`: off-white background, white surfaces, graphite
  text, forest green (`#426B5A`) for actions and selection, champagne (`#B89B68`) only for small accents, and the
  guideline's success, warning and error colours. Radii 6–8 px, one subtle shadow, transitions of about 150 ms.
- **Removed decoration.** Neon teal and purple, radial and decorative gradients, glows, the blurred header, the grid
  pattern and the sparkle icon on the model and agent boxes. Badges are small and muted.
- **Shell.** The menu is a fixed dark sidebar (240 px) with thin line icons (inline SVG: the page's content policy
  blocks `data:` images and was not loosened); on narrow screens it becomes a top bar.
- **Analysis form.** The optional "check time" field is gone: the freshness check no longer runs from this form and is
  not listed as "optional, not done". Saved references and the folder watch fold under "Saved references and folder
  watch". The examples are plain buttons. The model advice and the person's decision sit side by side.
- **Wording.** The English count line reads "Differences from the reference: 1 · findings inside the file: 1"; it said
  "1 differences" before.
- **Seen on screen.** With the demo files: "2 problems found", tiles 2 · 12 / 13 ("all checks ran") · 400 → 400 · 4 → 4,
  the same two findings, the model's "Unit change" with the Judge's "Advisory", 36 of 36 agents. History, agent office,
  quality and the agent run page were opened in the new look. The README screenshot was replaced.
- **Tests.** `apps/local/test_design.py`: the palette tokens, no old neon colours, glows, gradients or `data:` URIs, a
  sidebar menu with an icon and a translated label per entry, no check-time field in the form, the folded advanced
  section, no skipped-freshness line, the side-by-side model and decision boxes, and the count line for one. Two
  mutations (a radial gradient, the field put back) fail it.

## Increment 104 — review corrections in the documents (2026-12-21)

An outside review of main `bd19faf` (code and CI only, the app was not run) raised points that were checked against the
code before anything changed.

- **Agent roles.** The review read "A23 unavailable, A29 disabled" as missing code. Both executors exist: A23 runs only
  when the local model answers (the page says "needs a model"), A29 is off outside the sensor team. The map stays as it
  is; its module comment said only A29/A30 ask the model and now names all five (A02, A22, A23, A29, A30).
- **Limits.** The README now states three limits the review found: uploaded files get no freshness check since the
  check-time field was removed, folder watching works only while the page is open, and saved references are Base64 text
  with owner-only permissions, not encrypted.
- **Layers page.** `docs/layers.md` still described increment 15 ("no product UI"). It now describes the current app,
  checks, agent runtime, evidence, corrections and security, with what is not there.
- **Not changed.** CUSUM stays out (decided earlier). The check-time field stays removed (decided on 2026-12-20).
- **Tests.** `tests/test_layers_doc.py` checks that every path the layers page names exists and that its counts and
  model roles match the code; `tests/test_capability_map.py` checks that the roles whose executors ask the model are
  the registry's model roles and are named in the comment; `tests/test_readme_results.py` checks each new limit
  against the code behind it. A changed role list in the comment fails the test.

## Increment 105 — offsets inside the file, the corrected copy, timing between sensors and sensor health (2026-12-23)

- **Calibration offset that starts inside the file.** The spread probe (`hypotheses._spread_ratio`) read such an offset
  as more noise, because the step widens the whole file's spread. When one clear change point splits the values, the
  probe now uses the pooled spread within the two segments and the mean of the segment farther from the reference.
- **Change points and drift (A20, `aegisflow_dr.segments`).** A Gaussian mean/variance split after the references'
  cycle is removed (the period comes from the references; a mismatch of more than 10% makes the evidence "uncertain"),
  a cycle and step fitted together by alternating least squares, spikes clipped against a running median, step or
  gradual by SSE, flat sides (OLS slope plus two standard errors) and a Theil-Sen drift. The analysis page shows a
  level moving inside the file as a change to review (yellow), never as "no inconsistency".
- **A30 corrects only strong, verified steps.** A strong change point that is a step with flat sides, or a whole-file
  shift every quarter of the file agrees with. Gradual, uncertain and unchecked cases go to a person with their reason
  (`a30.manual`). A31 reads the original's SHA-256 before and after instead of reporting a constant.
- **The corrected copy.** The analysis page lists A30's proposals with A31's trial and A32's check; a person approves
  or rejects each one, and `/api/corrections/copy` makes a copy with only the approved items, for the very file the run
  analysed (SHA-256 checked). The report gives the records changed, mean / sd / median before and after, the difference
  from the reference, that every other column and earlier record is identical, and the original's hash.
- **Timing between sensors (A21).** For pairs related in the references, the lag (±12 records) at which they move
  together; a lag that moved by 2 or more records with the correlation 0.1 higher at the new lag is reported
  (`a21.lag`). Demo: the fixed checks pass 13/13, A21 measures 4 records (r 0.48 → 0.99).
- **Sensor health across analyses (History).** Each saved analysis keeps, per sensor, its distance from the reference
  in sd and A20's change record. The History page shows a table of the last 12 analyses per sensor and a slow drift
  across files (each of the last 3 analyses at least 0.2 sd farther, ending at 0.5 sd or more).
- **Measured.** `docs/evaluation/segments.md` and `docs/final/EXPERIMENTAL_EVALUATION.md`: on the unseen set
  held_out_2 the change points raise AegisFlow's recall from 0.549 to 0.784 with no false alarm on healthy files;
  the 60 automatic corrections are all on offsets (value error median 0.041, largest 0.180). The first unseen run (v1)
  corrected 2 drifts as offsets; that is why the rule was tightened and new sets were drawn. On real UCI data the
  proposals were off by a median 17.9%, which is written as a limitation.
- **Documents.** `docs/final/`: architecture, agent catalog, workflow, evaluation, limits, demo guide and defence guide.
- **Agent evaluation.** The calibration fix changes A24, A25 and A28 claims (one v1 case moves from two supported
  hypotheses to one), so both committed recordings were recorded again with the live local model (qwen3:4b,
  2026-12-22 and 2026-12-23, 1600 model calls over 560 runs each; prompts unchanged, every replay matched). The model
  side did not change (A23 kept 76.9% in v1). The deterministic loop did: stuck_sensor is now the sole supported
  hypothesis in every case (v1 66.7% to 100%, v2 61.5% to 100% on development), and the loop no longer misattributes
  the unmodelled amplitude change (v1 52.4% to 0%, v2 42.3% to 0% on development). The one v2 held-out A29 timeout
  of the old recording did not recur.

## Increment 106 — large files are analysed in about a minute again (2026-12-28)

- **Found by measuring the largest allowed files again.** The evidence layers added since increment 92 had made them
  slow: five references and a new file of 23,192 rows × 40 columns gave no result within 8 minutes, and A21 ran into its
  time limit. Files of a few hundred records hid this.
- **Three causes, no rule changed.** The search for a sensor's cycle and for its change point fitted every candidate
  exactly; now a cheaper formula ranks them and only those that rounding could make the best are fitted exactly
  (`changepoint.SCREEN`). The timestamps of a file were read and sorted again for every sensor. The relation checks
  turned the same cells into numbers again for every pair and lag.
- **Same results.** Old and new code gave the same output, character for character, for 800 change-point records (160 of
  them whole files) and for the relations, twin, usual level and cross-sensor checks of 50 generated file sets.
  `tests/test_changepoint.py` keeps a full search and compares it with the fast one to the last digit.
- **Measured** as in increment 92 (generated files, ×10 unit error in the second half of one sensor, local model on), from
  the requests the page sends to their answers:

  | Files | Result | Agent workflow | Workbench peak memory |
  | --- | --- | --- | --- |
  | 3 references + new file, 10,080 rows × 10 columns (0.9 MB each) | 10.6 s | 21.3 s | 335 MB |
  | 5 references + new file, 100,000 rows × 4 columns (4.5 MB each) | 35.6 s | 38.9 s | 1292 MB |
  | 5 references + new file, 23,192 rows × 40 columns (5.0 MB each) | 58.6 s | 72.1 s | 1622 MB |

- **Still slower than increment 92** (17.3 s and 835 MB for the last row), because the page now also computes the added
  evidence layers before it shows the result. The goal of 30 seconds for the largest files is not met.
- **The real-data card on the Quality page is current again.** The UCI trial had last been measured before the small-gap
  rule. Run again at the three sensitivities: 103 of 120 planted faults found at normal instead of 106 (97 instead of 100
  under "Problems"). Only planted dropouts changed, 19 to 16 of 20; the reason is in
  `docs/evaluation/real-data-uci-air-quality.md`.

## Increment 107 — the split of a probe is not called the start of a change (2026-12-28)

- **Found while reading the calibration example aloud.** Its card said that there is no clear change point, and two lines
  below that the change begins at record 374. The first is right: the shift covers the whole file. The probe
  `spread_ratio` splits a file without modelling its regular wave, and this file ends on the crest of one.
- **The wording changed, not the calculation.** The page now says that the values were measured in two parts and that this
  is not necessarily where a change starts. The supported explanation and the proposed correction were right before.
- **Tried and not kept:** taking the wave out inside the probe. Five measurements stayed the same, but one of the recorded
  model runs no longer replayed identically, so it would need a new recording with the local model.

## Increment 108 — a suggested verdict, and no "Ask again" that cannot work (2026-12-28)

- **The verdict panel now suggests one of the three verdicts**, with the reason, what to do first and what would change it.
  Fixed rules on the findings shown (`saAdvice` in `apps/local/sensor.js`), not the local model: a definite data error or a
  supported fault explanation suggests a real problem; sensors at the usual level of their hour or operating mode a false
  alarm; every other change has to be checked. Nothing is chosen for the person, and a clean file gets no suggestion.
- **Tried on eleven synthetic files on the page** (the five examples and six files of `docs/demo`). How often the
  suggestion is right has not been measured on a held-out set.
- **"Ask again" on a reopened analysis could only fail.** A saved analysis does not keep the files, so no run could start,
  and the failure was saved over the earlier comment. The page now says to choose the files again, and an analysis whose
  comment was overwritten this way shows the answer of its stored run.

## Increment 109 — the agent office says why an agent did not work (2026-12-28)

- **"No input" stood for two different things.** Agents the router did not pick for a file (A31 and A32 when there is
  no correction to try, A33 when there is nothing to approve) and agents whose local model is not running (A23, A29) had the same label, and both looked like a
  fault. They now read "not needed" and "model is off", with one sentence on why and what to do.
- **Only the page changed.** Routing, agent records and results are the same.

## Increment 110 — charts that can be read point by point (2026-12-28)

- **Pointing at a chart now shows the values of the nearest point**, on five charts: a sensor over time and its projection
  (History), the new file against the reference, measured against expected, and the usual level by hour or mode. Touch
  and the arrow keys work too. The box repeats values the chart already draws; no calculation changed. A long series is
  thinned to at most 600 points for drawing, and only the drawn points can be read.
- **The projection says why it stayed silent.** "Fewer than 5 analyses" stood under seven analyses, because the same file
  analysed again counts once. The sentence now says so.
- **The relation map's text said "left" and "right"** for two boxes that stand one above the other on most screens.

## Increment 111 — every chart answers the pointer, and the suggested verdict names its agents (2026-12-29)

- **The remaining charts can be read too**: the relation map (sensors and lines), the fault timeline, the ten boxes, the
  record-count bars, the sensor health table, the interval bars of the Quality page, and the live, incident and report
  charts. A drawing made of separate marks opens the box of the mark under the pointer; arrow keys go from mark to mark
  (the bars of the Quality page have their numbers next to them and take no keyboard stop). No calculation changed.
- **A finding lists only its first records.** Where it counts more than it lists, the timeline's box now names the start
  only, instead of a last record that is not the last.
- **The suggested verdict shows who stands behind it**: up to four agents that found a difference or a problem, up to
  four that ask for care, and whether the language model names the same explanation. The sentences are the agents' own
  claims from the run record. The suggestion itself still comes from fixed rules; how often it is right was not measured.
- **"Choose this and prepare the note"** fills in the verdict and a note that can be edited. Nothing is saved until the
  person saves it, and a note already written is kept.
- **The AI comment says what it means**: one sentence per mechanism, a summary of whether the measurements agree, and
  what the Judge's verdict means. A rejected answer is no longer called "no answer".
- **"Real problem" said "or the process changed"** while the suggestion told people to choose "False alarm" for a
  planned change. It now says "something unexpected happened". A clean file says that nothing has to be decided.
