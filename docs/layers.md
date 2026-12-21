# Current layer ownership

State on 2026-12-21 (main after increment 103). The original six-layer architecture was a target; this page records
what each layer holds now, what works and what is still only planned. Older text is kept in the archive.

- **L1 — Presentation:** `apps/local` is the working product: a local web app on 127.0.0.1 (plain HTML/CSS/JS served by
  `workbench.py`, token-protected API, strict CSP). Pages: Analysis (CSV/Excel upload, one to five references, results,
  PDF, decision), History, Agent office, Agent flow and Quality. Folder watching works only while the page is open.
  `apps/web` is an unused placeholder.
- **L2 — Integration:** file upload and folder watching in the app; local MCP tools, stateless A2A review over mTLS and
  read-only HTTPS adapters in `integration/`. There are no connectors to real plant systems.
- **L3 — Quality and diagnostics:** `profiling.py`, `baseline.py` and `sensor_team.py` hold the sensor
  checks (missing values, types and schema, duplicates, stuck values, spikes, level shifts, timestamps and sampling,
  volume, distribution shift, cross-sensor relations, physical limits). `changepoint.py` estimates one change onset;
  it is used for the simulated plant incidents, not in the sensor analysis. The order-data checks (`pipeline.py`,
  `batch.py`) are earlier work.
- **L4 — Agentic orchestration:** `agents/` runs the 36 catalog roles as contract-bound executors (router, waves,
  budgets, retries, Judge gate). Most wrap the deterministic checks. A02, A22, A23, A29 and A30 can ask the optional
  local model (Ollama, loopback only); its text is advisory and checked by the Judge (A27). `capability_map.py` states
  per role what code covers it: 17 implemented, 17 partial, A23 unavailable without the model, A29 disabled outside
  the sensor team. Roles are selected by fixed conditions on what earlier roles found; agents do not
  request new tasks or re-plan from evidence.
- **L5 — Evidence and remediation:** `storage/` keeps runs, evidence and event chains with SHA-256 digests; the app
  keeps analyses, references and decisions in owner-only JSON files (not encrypted). `hypotheses.py` tests a fixed
  catalog of candidate mechanisms with fixed probes; these are candidates, not proven causes. Corrections are tried on
  an in-memory copy (A30-A32) with a before/after comparison; the original file is never changed, and there is no
  applied-fix history or rollback because nothing is applied.
- **L6 — Security and operations:** `security/` implements TLS 1.3, mTLS and certificate/resource pins, bounded egress
  and local grants. CI runs Python 3.11, 3.12 and 3.14 with 100 % line and branch coverage of the core package,
  installed-package checks, dependency audit and history/PDF scanning. There is one local user; no tenants, managed
  secrets, central audit, telemetry, backup or deployment.

See the [current status](delivery/status.md), the [delivered inventory and roadmap](delivery/implementation-and-roadmap.md),
the [agent connection map](agents/README.md) and the README's Limits. Do not infer a working feature from a directory
or a registered role alone.
