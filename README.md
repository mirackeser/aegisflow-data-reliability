# AegisFlow — sensor data consistency analysis

Give AegisFlow a known-good sensor file (the reference) and a new file. It shows where the new file differs from the
reference or is inconsistent in itself, with the numbers behind each finding, and prints a report.

The core is a set of fixed, rule-based checks. A local model (`qwen3:4b`) only adds advisory suggestions, which the
Judge checks; without the model the result is the same. The tool does not find root causes, and its precision on real
data is unknown (see [Limits](#limits)).

![The analysis page with a result: "2 problems found", what to do next, the summary tiles and the start of the problems list](docs/media/analysis-screen.png)

## Goal

Notice faulty sensor data before it reaches a report or a decision:

1. Read CSV or Excel files (Turkish exports with semicolons and decimal commas too) and profile them.
2. Find differences from the reference (shifted or scaled values, missing values, missing rows, added or missing
   columns) and problems inside the file (spikes, stuck values, error codes, rows out of time order).
3. Show each finding in plain words with its measurements, and the candidate explanations that fixed probes support.
4. Save the result in a local history and as a PDF report, and export a saved analysis as a W3C PROV-JSON document
   (the files used with their SHA-256, the software, the result and the person's verdict).

5. Find a level that moves inside the file (a change point, step or gradual) and two related sensors that fall out of
   step (one sensor's clock or sampling shifted), which the fixed checks cannot see.
6. Propose a correction only for a strong, verified step; after a person approves it, make a corrected copy with a
   report (values changed, mean and standard deviation before and after, the original's SHA-256 unchanged). The
   uploaded file is never changed.
7. Follow each sensor across saved analyses and show a slow drift across files that no single file shows.

A sensor card per column (plain name, unit, physical lower and upper limit, and for the time column the expected
sampling interval) adds checks of its own: readings outside the limits, or a file sampled at another interval than the
card says, count as problems.

## Setup

Python 3.11 or later. Nothing is paid and no cloud account is needed.

```sh
python3 -m venv .venv && source .venv/bin/activate
python3 -m pip install ".[test,a2a,mcp,curation]"
python3 apps/local/workbench.py --state-dir /tmp/aegis-local-private --open
```

The page opens at `http://127.0.0.1:8765/analyze`. The local model is optional: with [Ollama](https://ollama.com) and
`qwen3:4b` installed, the page adds the model's advisory comment.

Each file may have at most 100,000 data rows and 40 columns, and at most 5 MB both as uploaded and once converted to
CSV. The page shows these limits under the upload area. In the largest case measured (five references and a new file
of 5 MB each, 40 columns), the result took 59 seconds, the agent workflow 72 seconds, and the workbench used at most
1.6 GB of memory. A week of minute readings from nine sensors with three references took 11 seconds. The measurements
are in [docs/delivery/status.md](docs/delivery/status.md), increment 106.

Tests (each suite on its own):

```sh
PYTHONPATH=src python3 -m unittest discover -s tests
PYTHONPATH=src python3 -m unittest discover -s apps/local
for f in apps/local/test_*.cjs; do node "$f"; done
```

## Demo

A five-minute demo with synthetic files, the clicks and the result seen on screen, with and without the local model:
[docs/demo.md](docs/demo.md) (in Turkish). The page also has five one-click synthetic examples (unit error, calibration
offset, missing values, missing rows, healthy file) in [`apps/local/examples/`](apps/local/examples/). The full presentation walk-through, with the
corrected copy, the clock shift and the slow drift across weekly files, is [docs/final/DEMO_GUIDE.md](docs/final/DEMO_GUIDE.md)
(in Turkish); its files are in [`docs/demo/`](docs/demo/).

The menu has four pages: **Analysis**, **History** (every analysis saved on this computer), **Agent office** (the 36
agent roles on the last analysis) and **Quality** (measured results). The local workbench is described in
[apps/local/README.md](apps/local/README.md).

## Results

Measured numbers only; the details and how to re-run them are in
[Results in one page](docs/evaluation/thesis-summary.md).

| Measurement | Result |
| --- | --- |
| 30 generated healthy file pairs, normal sensitivity | 0 / 30 with any finding |
| 120 faults planted into real data (UCI Air Quality, 6 kinds × 20), normal | 106 found; 100 of them under "Problems" |
| 26 unmodified real two-week pairs, normal | none clean; per pair a median of 5 problems and 9 changes to review |
| The same 120 faults, one per-column rule for all methods | range 10, three sigma 29, AegisFlow "Problems" 90 |
| 40 pure-noise files of 100,000 rows, normal | 3 / 40 with a chance warning (22 / 40 with a fixed threshold) |

## Limits

- **The core is rule-based.** Fixed checks and probes produce every finding. The local model only adds an advisory
  suggestion that the Judge checks; with the model off the findings are the same (measured on 560 recorded simulated
  cases, [What the local model adds](docs/evaluation/model-contribution.md)).
- **A real process that drifts is hard.** On the labelled water loop SKAB, with five healthy runs as references, the page shows
  a problem in 25 of 33 fault windows and in 8 of 33 healthy ones (three sigma: 21 and 7), and some change in all of them.
  On fresh generated files where only the process moved, 0 of 30 are called a problem (18 before)
  ([details](docs/evaluation/moving-process.md)). A flag means "different from the reference", not "faulty".
- **Two real datasets.** One air-quality station without fault labels and one test bench.
- **Small and slow shifts may appear only as "changes to review".** 2 of the 13 calibration offsets found on real
  data are there (9 before the 2026-12-22 spread-probe change), and a slow +3 °C drift over 1,000 rows gave only a
  change.
- **Offsets cost warnings on healthy data.** Since the spread probe measures each side of a clear change point, more
  warnings on unmodified real pairs are problems: 131 of 373 cards instead of 117, and 162 of 404 since
  small gaps count ([details](docs/evaluation/small-gaps.md)). Whether they are real is unknown.
- **Long healthy files: the threshold grows with the length.** With a fixed spike threshold, 22 of 40 pure-noise files
  of 100,000 rows had a chance spike. The threshold now never falls below a Bonferroni bound for the number of values
  tested (5 % per column and check); the same files give 3 of 40. Files below about 7,400 values are judged as before;
  in longer files a spike must be larger to count (5.03 instead of 4.5 robust standard deviations at 100,000).
- **The reference decides the result.** It must come from comparable conditions; a reference with the same fault
  hides it.
- **Freshness needs a check time.** The analysis form no longer asks for one, so for uploaded files the freshness
  check does not run and is not counted; the built-in examples still run it.
- **Folder watching needs the page open.** The browser tab picks up and analyses new files; with the app or the tab
  closed nothing is watched. It is not a background service.
- **Stored files are not encrypted.** Saved references are kept in `references.json` as Base64 text (an encoding, not
  encryption), protected only by owner-only file permissions on this computer.
- **No root cause, no production use.** Explanations are candidates supported by fixed probes, not proven causes. The
  model's comment is advisory. There is no production connection and no live agent operation.

The repository also holds earlier work (an order-data tool, a simulated plant, protocol and accounting increments). It
stays in the code but is not part of the sensor analysis; see [docs/README.md](docs/README.md).

License: [Apache-2.0](LICENSE) ([NOTICE](NOTICE)). The earlier prototype at
https://github.com/aegisflow-ai-labs/Aegisflow-ai is separate and unchanged.
