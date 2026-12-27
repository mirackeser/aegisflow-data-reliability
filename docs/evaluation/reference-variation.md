# Three second looks before a sensor is blamed

A distribution check, a correction and a correlation can each point at a healthy sensor. This page measures three
questions the system now asks first. None of them has a threshold of its own.

| Question | Module | What it changes |
|---|---|---|
| Do the reference files differ from each other as much as the new file differs from them? | `aegisflow_dr.variation` | the finding stays and gets a sentence: this may be usual variation |
| Does the sensor still go with the others? | `aegisflow_dr.twin`, asked by A30 | no automatic correction is proposed; a person decides |
| Was the pair related in most windows of the references, or only by chance? | `aegisflow_dr.relations`, asked by A21 and the relation map | a chance relation cannot be "broken" or "out of step" |

Measured on 2026-12-27. Module: [`aegisflow_dr.variation_eval`](../../src/aegisflow_dr/variation_eval.py), tests:
`tests/test_variation.py`, `tests/test_agents_second_look.py`, `tests/test_sensor_team.py`.

```bash
PYTHONPATH=src python3 -m aegisflow_dr.variation_eval --jobs 10
```

## Set-up

The files, faults and scoring are those of [methods.md](methods.md), on groups no other measurement uses: three reference
files and one new file of 400 records per group. In the coupled world three sensors follow a common load and `humidity`
wanders on its own.

All three problems were seen on groups 1500–1529, which [methods.md](methods.md) uses. The numbers below come from other
groups. For the first two questions the rule was fixed before its groups were run. For the third, two weaker rules (a
reference file against all references, and against the other references) still left false breaks on groups 1500–1529 and
1830–1929. They were dropped, and the rule the relation module already used was measured on groups 1930–2029.

## 1. The references' own variation (groups 1700–1729)

Each reference file is compared with a baseline of the other reference files, by the rule of the finding (PSI). If the
new file's PSI is at most 1.5 times the largest of these values, the shift is within the references' own variation. The
1.5 is the margin `segments` already uses. At least three reference files are needed.

The table leaves out a sensor that has no other evidence than such a shift. On the page it is not left out.

| System | Faults found | Exactly the faulty sensor | Clean files flagged | Process changes flagged |
|---|---|---|---|---|
| Full system | 744/750 (98–100%) | 584/750 (75–81%) | 10/60 (9–28%) | 12/30 (25–58%) |
| With the references' own variation | 739/750 (97–99%) | 647/750 (84–89%) | 5/60 (4–18%) | 10/30 (19–51%) |

The price: 5 faults would no longer be found (one late clock, one offset, one replaced sensor, two double offsets), and
the sentence stood on a faulty sensor in 7 of 750 files. That is why the finding stays on the page.

## 2. No correction for a sensor that moved with the others (groups 1730–1829)

| New file | Twin asked | Correction proposed for the faulty sensor | For a healthy sensor |
|---|---|---|---|
| process change | no | – | 12/100 (7–20%) |
| process change | yes | – | 0/100 (0–4%) |
| offset | no | 3/100 (1–8%) | 0/100 (0–4%) |
| offset | yes | 3/100 (1–8%) | 0/100 (0–4%) |
| unit error | no | 70/100 (60–78%) | 0/100 (0–4%) |
| unit error | yes | 70/100 (60–78%) | 0/100 (0–4%) |

Before this change, A30 proposed to "correct" healthy sensors in 12 of 100 files in which only the process had moved. A
person still had to approve it, but the proposal was wrong. No right proposal was lost.

Offsets are rarely corrected here (3 of 100): the common load moves all the time, so A20 seldom finds a step with flat
sides, and the item goes to a person.

## 3. Pairs related by chance (groups 1930–2029)

| New file | Broken pair, before | Broken pair, now | Timing shift, before | Timing shift, now |
|---|---|---|---|---|
| clean | 3/100 (1–8%) | 0/100 (0–4%) | 3/100 (1–8%) | 0/100 (0–4%) |
| process change | 2/100 (1–7%) | 0/100 (0–4%) | 2/100 (1–7%) | 0/100 (0–4%) |
| noise | 100/100 (96–100%) | 100/100 (96–100%) | 3/100 (1–8%) | 0/100 (0–4%) |
| stuck sensor | 81/100 (72–87%) | 81/100 (72–87%) | 3/100 (1–8%) | 0/100 (0–4%) |
| late clock | 3/100 (1–8%) | 0/100 (0–4%) | 4/100 (2–10%) | 1/100 (0–5%) |

A21 still misses the late clock in these files (1 of 100). The common load changes slowly, so five records make little
difference to a correlation. The full system finds most late clocks through the twin ([methods.md](methods.md)).

## Limits

- Generated data and faults by the authors of the modules. Files of one group share their references, so the intervals
  are optimistic.
- Three references give a rough ceiling. A real fault of about the size of the references' own variation gets the
  sentence too: it says these references cannot tell the two apart, not that the sensor is healthy.
- If two of three related sensors fail in the same way, the twin can take them for a process change. The correction then
  also goes to a person, with the reason that the sensors moved together.
- A pair that goes together only over long cycles, not within 60 records, counts as not steady and is not judged.
- On real data the effect is much smaller: with three references the problem flags on unmodified windows fall from 90 to
  79, and no window becomes clean ([real-data-second-looks.md](real-data-second-looks.md)).
