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

## Three more fault kinds (2026-12-27)

The panel now also offers an **intermittent** offset (20 records on, 20 off), a **replaced** sensor (wider swing, 1 sd
lower) and an **offset with six spikes**. "The same fault on two sensors" plants one fault on two sensors from the same
record on, as a shared supply or logger would. A late sensor clock is not offered: the sensors of the example file do not
depend on each other, so a delay would leave no trace there. It has its own demo files.

For the three new kinds, "right explanation" was fixed before the first run. Intermittent: a level shift, spikes, a
distribution shift or more noise. Replaced: a change point, a level shift or a distribution shift. Offset with spikes:
both "calibration offset" and a spike finding.

**First run** (240 rounds, seed 50000000): found 224, right explanation 182. The offset with spikes was found in 25 of 25
rounds but explained in none. The spread probe used the plain standard deviation, and six spikes of 8 sd widen it by
about 40%, so the offset no longer looked like one. The probe now sets a few far values aside (at most 5% of a segment)
and records how many. On the same rounds the explanation went from 0 to 17 of 25; no other row changed. The held-out
hypothesis measurement, the multi-fault measurement and the method comparison gave the same results before and after.
So did the 621 files of [segments.md](segments.md) (`held_out_2` and `period_mismatch_2`), including every proposed
correction. The real UCI data was measured
again on 2026-12-27: the 34 proposals and their errors are the same ([real-data-second-looks.md](real-data-second-looks.md)).

**New seed after the change** (240 rounds, seed 53000000, not looked at before):

| Fault | Rounds | Found | Only that sensor | Right explanation | Start within 5 | Points |
|---|---|---|---|---|---|---|
| offset | 15 | 15/15 (100%) | 15/15 (100%) | 11/15 (73%) | 15/15 (100%) | 56/60 |
| unit | 27 | 27/27 (100%) | 27/27 (100%) | 27/27 (100%) | 27/27 (100%) | 108/108 |
| noise | 20 | 20/20 (100%) | 20/20 (100%) | 12/20 (60%) | not asked | 52/60 |
| stuck | 23 | 23/23 (100%) | 23/23 (100%) | 20/23 (87%) | not asked | 66/69 |
| gap | 17 | 15/17 (88%) | 15/17 (88%) | 14/17 (82%) | not asked | 44/51 |
| scattered | 18 | 11/18 (61%) | 11/18 (61%) | 11/18 (61%) | not asked | 33/54 |
| spike | 26 | 26/26 (100%) | 26/26 (100%) | 26/26 (100%) | not asked | 78/78 |
| drift | 25 | 25/25 (100%) | 25/25 (100%) | 25/25 (100%) | not asked | 75/75 |
| intermittent | 22 | 22/22 (100%) | 22/22 (100%) | 16/22 (73%) | not asked | 60/66 |
| replacement | 23 | 23/23 (100%) | 23/23 (100%) | 23/23 (100%) | 19/23 (83%) | 88/92 |
| offset_spike | 24 | 24/24 (100%) | 24/24 (100%) | 16/24 (67%) | 23/24 (96%) | 87/96 |
| **all** | 240 | 231/240 (96%) | 231/240 (96%) | 201/240 (84%) | 84/89 (94%) | 747/809 |

The explanation still fails for small offsets: with 1 sd it was right in 3 of 9 rounds, with 2 or 3 sd in 13 of 15.

**After the rule for small gaps** ([small-gaps.md](small-gaps.md), 2026-12-27) the same 240 rounds of seed 53000000 give 240
found and 211 rightly explained. The 9 rounds missed before were gaps and scattered empty values. The rounds had been seen
before.

**Two different faults on two sensors** (60 rounds, seed 54000000). Both found: 52 of 60.

| Fault kind | Faults | Found | Right explanation | Start within 5 |
|---|---|---|---|---|
| offset | 15 | 15/15 (100%) | 14/15 (93%) | 15/15 (100%) |
| unit | 10 | 10/10 (100%) | 10/10 (100%) | 10/10 (100%) |
| noise | 16 | 16/16 (100%) | 9/16 (56%) | not asked |
| stuck | 9 | 9/9 (100%) | 8/9 (89%) | not asked |
| gap | 7 | 4/7 (57%) | 3/7 (43%) | not asked |
| scattered | 10 | 5/10 (50%) | 5/10 (50%) | not asked |
| spike | 10 | 10/10 (100%) | 10/10 (100%) | not asked |
| drift | 13 | 13/13 (100%) | 13/13 (100%) | not asked |
| intermittent | 11 | 11/11 (100%) | 9/11 (82%) | not asked |
| replacement | 13 | 13/13 (100%) | 13/13 (100%) | 12/13 (92%) |
| offset_spike | 6 | 6/6 (100%) | 4/6 (67%) | 6/6 (100%) |
| **all faults** | 120 | 112/120 (93%) | 98/120 (82%) | 43/44 (98%) |

**The same fault on two sensors** (60 rounds, seed 55000000). Both found: 56 of 60.

| Fault kind | Faults | Found | Right explanation | Start within 5 |
|---|---|---|---|---|
| offset | 12 | 12/12 (100%) | 11/12 (92%) | 12/12 (100%) |
| unit | 12 | 12/12 (100%) | 12/12 (100%) | 12/12 (100%) |
| noise | 8 | 8/8 (100%) | 6/8 (75%) | not asked |
| stuck | 4 | 4/4 (100%) | 4/4 (100%) | not asked |
| gap | 22 | 14/22 (64%) | 14/22 (64%) | not asked |
| spike | 10 | 10/10 (100%) | 10/10 (100%) | not asked |
| drift | 10 | 10/10 (100%) | 10/10 (100%) | not asked |
| intermittent | 8 | 8/8 (100%) | 8/8 (100%) | not asked |
| replacement | 16 | 16/16 (100%) | 16/16 (100%) | 15/16 (94%) |
| offset_spike | 18 | 18/18 (100%) | 9/18 (50%) | 17/18 (94%) |
| **all faults** | 120 | 112/120 (93%) | 100/120 (83%) | 56/58 (97%) |

The analysis scores each sensor on its own and does not claim a common cause.

Seeds of runs before 2026-12-27 drew from eight fault kinds, so with the present version they give other rounds.

## Limits

- Synthetic data only: one healthy file, three sensors, one reference file. The labels exist because the faults were
  planted. This does not measure precision on real data.
- A round of this measurement is one fault on one sensor. Two-fault rounds (the second fault on another sensor) are
  measured in [multi-fault.md](multi-fault.md).
