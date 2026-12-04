# Documents: where to start

The repository has many Markdown files because each delivery increment kept its own evidence. Most readers need only
the first group.

## Read first

| Document | What it tells you |
| --- | --- |
| [README](../README.md) | What the project does, how to install and run it (section "Start here") |
| [Local workbench](../apps/local/README.md) | The web page: how to start it, every screen, the local security boundary |
| [Current status](delivery/status.md) | What is delivered now, increment by increment |
| [Agents](agents/README.md) | The 36 roles, what each does in a sensor analysis, what the local model may and may not do |

## Evaluation (measured, not claimed)

- [Results in one page](evaluation/thesis-summary.md): the measured numbers for the thesis, with their limits
- [Evaluation index](evaluation/README.md): the check, hypothesis, profiling and agent evaluations with their numbers
- [Latest results](evaluation/latest.md)
- [Trial on real sensor data](evaluation/real-data-uci-air-quality.md): a public air quality dataset, what it found, what it changed, and how many planted faults it caught

## Design and decisions

- [Original Turkish architecture](architecture.md) and [PDF](AegisFlow-AI-Mimari-v1.0.pdf): the design archive, not measured results
- [Architecture decision records](adr/): one file per decision, numbered
- [Model selection](decisions/model-selection-dossier.md): why `qwen3:4b` runs locally and nothing is paid

## Security

- [Repository hygiene](security/repository-hygiene.md): what may never enter Git
- [Security policy](../SECURITY.md)

## History (for audit, not for a first read)

- [`archive/`](archive/): the evidence of increments 1–45 (`increment-*.md`), oldest first, and two early reviews.
  Later increments are recorded in [status](delivery/status.md)
- [Implementation inventory and roadmap](delivery/implementation-and-roadmap.md) and [backlog](delivery/backlog.md)
- `contracts/`, `research/`, `source/`, `superpowers/`: contracts, research notes, source provenance and working plans
