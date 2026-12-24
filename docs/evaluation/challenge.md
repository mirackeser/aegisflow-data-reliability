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
drawn at random:

| Fault | Rounds | Found | Only that sensor | Right explanation | Start within 5 | Points |
|---|---|---|---|---|---|---|
| offset | 12 | 12/12 (100%) | 12/12 (100%) | 9/12 (75%) | 12/12 (100%) | 45/48 |
| unit | 15 | 15/15 (100%) | 15/15 (100%) | 0/15 (0%) | 15/15 (100%) | 45/60 |
| noise | 16 | 16/16 (100%) | 16/16 (100%) | 5/16 (31%) | not asked | 37/48 |
| stuck | 11 | 11/11 (100%) | 11/11 (100%) | 8/11 (73%) | not asked | 30/33 |
| gap | 11 | 9/11 (82%) | 9/11 (82%) | 9/11 (82%) | not asked | 27/33 |
| scattered | 26 | 16/26 (62%) | 16/26 (62%) | 16/26 (62%) | not asked | 48/78 |
| spike | 13 | 13/13 (100%) | 13/13 (100%) | 13/13 (100%) | not asked | 39/39 |
| drift | 16 | 16/16 (100%) | 16/16 (100%) | 16/16 (100%) | not asked | 48/48 |
| **all** | 120 | 108/120 (90%) | 108/120 (90%) | 76/120 (63%) | 27/27 (100%) | 319/387 |

The unmodified healthy file names no sensor.

## What it shows

- The planted sensor was found in 108 of 120 rounds. No round named another sensor as well.
- **Mid-file unit errors** are found and located, but the unit-change probe never supports them (0 of 15). It reads
  the whole file, and a ×10 step from record 100–300 does not look like a whole-file unit change. This is a known
  limit, and it is the target of the next change.
- **Noise increases** are found every time, but the noise probe supports only 5 of 16.
- **Scattered empty values** at 40 of 400 records are often within the reference's normal empty rate, so 10 of the 26
  rounds are missed.

## Limits

- Synthetic data only: one healthy file, three sensors, one reference file. The labels exist because the faults were
  planted. This does not measure precision on real data.
- A round is one fault on one sensor. Combined faults are not planted.
