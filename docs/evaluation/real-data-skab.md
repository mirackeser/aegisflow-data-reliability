# Labelled faults of a real test bench (SKAB)

The first measurement on real data **with fault labels**, run on 2026-12-27. **On this bench AegisFlow does not tell a
faulty window from a healthy one: it flags both.** Three sigma does better.

> **On 2026-12-28** the page was changed because of this result ([moving-process.md](moving-process.md)). The tables here count
> every card. Counting what the page calls a *problem*, with five other runs as references, 25 of 33 fault windows and 8 of 33
> healthy ones are flagged (before the change 32 and 18; three sigma 21 and 7).

## Data

[SKAB](https://github.com/waico/SKAB) (Katser and Kozitsin, 2020, doi:10.34740/KAGGLE/DSV/1693952), commit `b2c0d46`,
GPL-3.0, downloaded with the owner's approval and not committed. A pump moves water round a loop. Eight sensors are read
about once a second. In 34 runs of 745 to 1,327 records something is done to the loop: a valve is closed (20 runs), or
water leaks, the rotor is unbalanced, the pump cavitates, warm water is added (14 runs). Every record is labelled.

These are faults of the **process**. AegisFlow was built for faults of the **data**: calibration, units, stuck or missing
values. The labels name no sensor, so only whether a window is flagged can be scored.

## Method

Tool: `tools/real_data_skab.py`. Every method gets the same windows and the rules of [methods.md](methods.md).

- **The run as its own reference.** Fixed after looking at the labels only. Reference: records 1–400, as in SKAB's own
  protocol. Healthy window: the up to 200 records right before the labelled start. Fault window: 200 records from 50
  before the start on. `other/2` is left out (its fault starts at record 105), `other/13` has too few healthy records.
- **Other runs as the reference.** Added after the first result, because the product is meant to be used with several
  healthy files, and tried on the valve1 runs first. References: the healthy beginnings of the five runs nearest in time.
- *New* is stricter: something is named in the fault window that is not named in the healthy window of the same run.

## Results

**The run as its own reference**

| Method | Fault windows flagged | Healthy windows flagged | Something new named |
|---|---|---|---|
| range | 30/33 (76–97%) | 9/32 (16–45%) | 29/32 (76–97%) |
| three_sigma | 31/33 (80–98%) | 14/32 (28–61%) | 31/32 (84–99%) |
| isolation_forest | 19/33 (41–73%) | 2/32 (2–20%) | 18/32 (39–72%) |
| lof | 29/33 (73–95%) | 10/32 (18–49%) | 19/32 (42–74%) |
| AegisFlow, fixed checks | 33/33 (90–100%) | 32/32 (89–100%) | 22/32 (51–82%) |
| AegisFlow, full | 33/33 (90–100%) | 32/32 (89–100%) | 21/32 (48–80%) |

**Other runs as the reference**

| Method | Fault windows flagged | Healthy windows flagged | Something new named |
|---|---|---|---|
| range | 21/33 (47–78%) | 5/33 (7–31%) | 20/33 (44–75%) |
| three_sigma | 21/33 (47–78%) | 7/33 (11–38%) | 18/33 (38–70%) |
| isolation_forest | 2/33 (2–20%) | 0/33 (0–10%) | 2/33 (2–20%) |
| lof | 18/33 (38–70%) | 2/33 (2–20%) | 17/33 (35–68%) |
| AegisFlow, fixed checks | 33/33 (90–100%) | 33/33 (90–100%) | 7/33 (11–38%) |
| AegisFlow, full | 33/33 (90–100%) | 32/33 (85–99%) | 10/33 (17–47%) |
| AegisFlow, without what the references vary by | 10/33 (17–47%) | 5/33 (7–31%) | 8/33 (13–41%) |

The strongest change point lay within 30 records of the labelled start in 9 of 33 runs (median 49 records off, 30 located).

## Why

- **The healthy process moves.** In 15 of the 32 runs with a healthy window the mean temperature of that window lies at
  least one standard deviation of the reference away from it; in `other/9` it goes from 87.8 to 87.2 while 50 neighbouring
  records spread by 0.25. AegisFlow asks "is this the same distribution as the reference?", and here the true answer is no. Three sigma
  asks "is a record outside what was seen?", which forgives such a drift. For a slowly moving process that is the better
  question.
- **The system knows, but only says so beside the finding.** With five references, in 27 of 33 healthy windows every
  finding carries the remark that the references differ from each other as much. So it does in 23 of 33 fault windows.
- **Turning that remark into a filter was tried and dropped.** It cuts flagged healthy windows from 32 to 5, and flagged
  fault windows from 33 to 10. That hides more than it helps.

No rule or threshold of the product had been changed when these tables were made, so nothing in them is fitted to SKAB.

## What follows

- Use AegisFlow where a healthy file repeats itself, or give it references that cover the usual movement. In a process that
  drifts, a flag from it means "different", not "faulty".
- The numbers on generated data ([methods.md](methods.md)) are a best case, and this is the evidence for it.
- SKAB's published results score single records with models trained per run. AegisFlow judges files, so its numbers are not
  comparable with that leaderboard and none is claimed.

## Limits

One bench, 33 runs, most of them the same experiment repeated, so the runs are not independent. The fault window keeps 50
healthy records at its start. The window lengths are ours.

## Reproduce

```bash
PYTHONPATH=src python3 tools/real_data_skab.py <SKAB data folder> --jobs 8 > skab.json
```
