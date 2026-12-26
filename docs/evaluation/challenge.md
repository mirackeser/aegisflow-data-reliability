# Challenge mode: secret planted faults

The analysis page has a "Challenge the system" panel. A person picks a fault, a sensor and a size, or leaves any of
them secret. The page plants the fault in a copy of the healthy example file (`apps/local/examples/healthy.csv`) and
runs the normal analysis on that copy against `reference.csv`. Only after the result is shown does it reveal what was
planted and score four questions:

1. **Found:** is there a problem or a change on the planted sensor?
2. **Only that sensor:** is no other sensor named?
3. **Right explanation:** for a fault with a catalog mechanism, does a fixed probe support that mechanism (A24)? For
   spikes, is there a spike finding? For slow drift, is there drift, change-point or distribution-shift evidence?
4. **Start within 5 records:** asked for offsets and unit errors, which begin at one record. Does the strong change
   point fall within 5 records of the planted start?

The planting runs in the browser (`apps/local/challenge.js`). Nothing about the fault is sent to the server or the
agents. Rounds are drawn from a seed, so a round can be replayed.

## Measured: 120 secret rounds

Tool: [`tools/challenge_trial.cjs`](../../tools/challenge_trial.cjs). It uses the page's own planting and scoring and
the same endpoints as the page, at normal sensitivity:

```bash
node tools/challenge_trial.cjs 20261228 120 > challenge.json
node tools/challenge_trial.cjs --markdown < challenge.json
```

Measured on 2026-12-24 (seed 20261228). Every fault kind, sensor, size and start (records 100 to 300 of 400) was
drawn at random. The first run showed that mid-file unit errors were never explained; the unit probe was then changed
(below) and the same 120 rounds were run again. The other rows did not change.

| Fault | Rounds | Found | Only that sensor | Right explanation | Start within 5 | Points |
|---|---|---|---|---|---|---|
| offset | 12 | 12/12 (100%) | 12/12 (100%) | 9/12 (75%) | 12/12 (100%) | 45/48 |
| unit, before the change | 15 | 15/15 (100%) | 15/15 (100%) | 0/15 (0%) | 15/15 (100%) | 45/60 |
| unit, after the change | 15 | 15/15 (100%) | 15/15 (100%) | 15/15 (100%) | 15/15 (100%) | 60/60 |
| noise | 16 | 16/16 (100%) | 16/16 (100%) | 5/16 (31%) | not asked | 37/48 |
| stuck | 11 | 11/11 (100%) | 11/11 (100%) | 8/11 (73%) | not asked | 30/33 |
| gap | 11 | 9/11 (82%) | 9/11 (82%) | 9/11 (82%) | not asked | 27/33 |
| scattered | 26 | 16/26 (62%) | 16/26 (62%) | 16/26 (62%) | not asked | 48/78 |
| spike | 13 | 13/13 (100%) | 13/13 (100%) | 13/13 (100%) | not asked | 39/39 |
| drift | 16 | 16/16 (100%) | 16/16 (100%) | 16/16 (100%) | not asked | 48/48 |
| **all, before** | 120 | 108/120 (90%) | 108/120 (90%) | 76/120 (63%) | 27/27 (100%) | 319/387 |
| **all, after** | 120 | 108/120 (90%) | 108/120 (90%) | 91/120 (76%) | 27/27 (100%) | 334/387 |

The unmodified healthy file names no sensor, before and after.

**A new seed, after the change** (seed 40000000, 120 rounds, not looked at before; the code was not changed after it):
found 113/120 (94%), only that sensor 113/120, right explanation 100/120 (83%), start within 5 records 31/31, points
357/391. Unit errors 14/14 explained; noise 11/19; scattered 12/18 found. The healthy file names no sensor.

## The change it led to

The unit probe (`scale_ratio`, `src/aegisflow_dr/hypotheses.py`) compared the median of the whole new file with the
reference median. A ×10 step from record 100–300 leaves the whole-file median between the two levels, so it never
looked like a power of ten. Now, when the whole file does not support a unit change and one clear change point splits
the values, the segment farther from the reference (in log scale) is measured on its own, and its median and spread
ratios go through the same unit rules. Only a split that those rules support is used, and the record where it starts
is reported (`split_at`). The correction (A30) already used the change point, so it now proposes "divide by 10 from
the step". On the synthetic held_out_2 files (seen before, so not an unseen-set number) the 18 mid-file unit changes
went from 0 to 18 proposals, all cleared on the copy; healthy files, drifts and offsets got the same proposals as before.

## What it shows

- The planted sensor was found in 108 of 120 rounds. No round named another sensor as well.
- **Mid-file unit errors** are now explained in every round (15 of 15, and 14 of 14 with the new seed).
- **Noise increases** are found every time, but the noise probe supports only 5 of 16 (11 of 19 with the new seed).
- **Scattered empty values** at 40 of 400 records are often within the reference's normal empty rate, so 10 of the 26
  rounds are missed.

## Limits

- Synthetic data only: one healthy file, three sensors, one reference file. The labels exist because the faults were
  planted. This does not measure precision on real data.
- A round of this measurement is one fault on one sensor. Two-fault rounds (the second fault on another sensor) are
  measured in [multi-fault.md](multi-fault.md).
