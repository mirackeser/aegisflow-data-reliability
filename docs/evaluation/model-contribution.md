# What the local model adds

A reviewer is likely to ask what the language model is for, since the result is the same without it. This report
measures it on the recorded agent corpus, the same one as [agents-v2.md](agents-v2.md), by running every case twice:
once with the model's recorded answers and once with the model unreachable.

Measured on 2026-12-13 and again on 2026-12-23 with the new recording. Tool: [`tools/model_contribution.py`](../../tools/model_contribution.py)
(`PYTHONPATH=src python3 tools/model_contribution.py --json`). No model is needed to re-run it: the answers of
`qwen3:4b` (recorded again on 2026-12-23 after the calibration fix, same prompts) are replayed by the SHA-256 of each exact request.

## Corpus

40 groups × 14 simulated scenarios = 560 cases (development 364, validation 70, held-out 126). Eleven scenarios have a
catalog mechanism behind them (440 cases); `clean` and two faults outside the catalog (a sign flip and a seasonal
amplitude change) do not (120 cases). The model roles are A02 (planner note), A23 (mechanism suggestion) and A29
(remediation draft).

## Results

**1. The rule-based part does not change.** The claims of the specialists and of the deterministic hypothesis loop
(A24), with the Judge's verdicts on them, were the same with and without the model in **560 of 560 cases**
[99.3–100 %]. With the model off every run ends as "completed with gaps".

One accepted claim outside that part differs: the approval request (A33) for the model's remediation draft. It exists
only when A29 wrote a draft, so it differs in all 560 cases (no A29 call timed out in this recording).

**2. What the Judge did with the model's claims** (model on, all 560 cases)

| Role | Kept as advisory | Rejected | Accepted as a finding |
| --- | --- | --- | --- |
| A23, mechanism suggestion | 960 | 80 (the mechanism does not explain the observation) | 0 |
| A29, remediation draft | 560 | 0 | 0 |
| A02, planner note | 520 | 0 | 0 |

A02 also has 560 accepted claims; they are its rule-based task intake and are the same with the model off.

**3. Where the model's first suggestion (A23) is right, against the loop** (the 440 cases with a catalog mechanism)

| What the deterministic loop supported | Cases | A23's first choice is the injected mechanism |
| --- | --- | --- |
| only the injected mechanism | 440 | 440 [99.1–100 %] |

So in all 440 cases the model repeats what the loop already settled. In the first recording (2026-11-28) the loop also
supported a calibration offset in 14 stuck-sensor cases and the model put the right one first; after the calibration
fix (the spread is measured within the segments of one clear change point) the loop settles those 14 alone, so that
ordering no longer adds information.

**4. Faults outside the catalog and clean data** (120 cases): A23 names a catalog mechanism that is not there in 40
[25.5–42.2 %], and so does the loop in 40 [25.5–42.2 %]. They fail on different scenarios: the model on all 40
seasonal amplitude changes, the loop on all 40 sign flips (before the calibration fix the loop also failed on 19 of the
40 amplitude changes). Neither names one on the 40 clean cases.

## What it means

- The model is not needed for any finding: the sensor analysis page's result and cards come from fixed checks, and inside
  the agent run the rule-based claims are identical without it.
- Its measured use is small: a remediation draft and a planner note, kept as advice. On the catalog cases its
  suggestion adds nothing the loop has not settled. The Judge rejected 80 of its 1,040 mechanism claims (7.7 %).
- This is a design choice in line with the literature on model-based judges and multi-agent failures (Zheng et al.,
  2023; Cemri et al., 2025): the model's output never becomes evidence by itself.

## Limits

- Simulated scenarios only. The scenarios, readings, signatures and probes were written by the same authors, so
  agreement means the model maps documented signatures to readings, not that it diagnoses real faults.
- Agreement with the user's decisions is **not measured**: the corpus has injected labels, not decisions by people. It
  needs technicians' decisions on real warnings, for example in a pilot.
- Cases of one group share a baseline, so pooled intervals are optimistic.
- One model (`qwen3:4b`, 4-bit), one recording; temperature 0 does not guarantee the same answers on other hardware.
