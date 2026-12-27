# Final architecture

State on 2026-12-27. What runs, where, and what each part decides. Detailed layer ownership is in
[../layers.md](../layers.md); the roles are in [AGENT_CATALOG.md](AGENT_CATALOG.md).

## One local program

`apps/local/workbench.py` serves a plain HTML/CSS/JS page on `127.0.0.1:8765` with a token-protected JSON API and a
strict Content-Security-Policy. Everything runs on this computer: no cloud service, no account, no paid API. Files
stay in an owner-only state folder (`--state-dir`).

```mermaid
flowchart LR
  Page[Analysis page<br/>sensor.js] -->|/api/profile| Profile[profiling.py<br/>in-file checks]
  Page -->|/api/baselines/save, compare| Baseline[baseline.py<br/>new file vs reference]
  Page -->|/api/baselines/investigate| Hyp[hypotheses.py<br/>fixed probes]
  Page -->|/api/baselines/segments| Seg[segments.py<br/>change points and drift]
  Seg --- Rel[relations.py, twin.py, profiles.py<br/>relations and rules, sensor twin, context profiles]
  Page -->|/api/agents/run| Agents[agents/<br/>36 roles, Judge]
  Agents --> Profile & Baseline & Hyp & Seg
  Agents -->|optional, loopback| LLM[Ollama qwen3:4b<br/>advisory only]
  Agents --> Team[sensor_team.py<br/>checks, A30 proposal, A31 copy, A32 regression]
  Page --> Store[(owner-only JSON:<br/>history, references, decisions)]
```

## What decides a finding

1. **Fixed checks** (`profiling.py`, `baseline.py`, `sensor_team.py`): missing values, types and schema, duplicates,
   stuck values, spikes, level shifts, timestamps and sampling, volume, distribution shift, cross-sensor relations,
   physical limits from the sensor card. They produce every card on the page.
2. **The page's classification** (`sensor.js`, `saModel`): a card is a *Problem* or a *Change to review*
   (a card counts as a change to review when it is not severe, its checks are only distribution shift, level shift
   or outliers, and no probe supports an explanation other than a genuine change). This classification is unchanged
   by the change point work.
3. **Fixed probes** (`hypotheses.py`): candidate explanations (unit change, calibration offset, noise increase, ...)
   are supported or refuted by measured probes. They are candidates, not proven causes.
4. **Change point evidence** (`segments.py`, A20): where a level changes inside the file, whether as a step or
   gradually, and whether it is larger than the healthy references themselves show. It is shown as a note under the
   card and a marker on the chart, and drives the correction rule; it never creates or removes a Problem.
5. **Relations, process rules, sensor twin and context profiles** (`relations.py`, `twin.py`, `profiles.py`): what the
   other sensors, the rules a person wrote, and the usual level at this hour or in this operating mode say about a
   sensor. They are shown beside the cards as evidence and do not change the fixed comparison. When every changed sensor
   moved together, the page reads it as a process change.
6. **The local model** (optional): suggestions only. The Judge (A27) rejects any claim whose evidence is missing,
   altered or outside the run. With the model off, findings and corrections are identical.

## Corrections never touch the file

A30 proposes a subtraction or division only for a supported unit change or calibration offset, and only when A20's
evidence makes it safe (a verified step, or a whole-file shift seen in every quarter), or when the sensor twin singles
out that sensor and shows a clean step (`twin_fix`). A31 applies the proposal to a
copy in memory and records the original's SHA-256 before and after; A32 checks the copy for new findings; A33 waits
for a person. Nothing is written back.

## Evidence and provenance

Each run stores its evidence with SHA-256 digests (`storage/`), every claim names the evidence it rests on, and a
saved analysis exports as W3C PROV-JSON (files and their digests, software, result, the evidence layers used, the
person's verdict). The relation, twin, context and change point evidence is kept with it, never the raw files.

## What is not there

No connection to a plant system or historian, no background service (folder watching needs the page open), no
encryption of stored files, one local user, no deployment. See [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).
