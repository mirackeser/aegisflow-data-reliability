# Problems and changes when the healthy process moves

[SKAB](real-data-skab.md) showed the weakest spot of the system: a healthy process that wanders is flagged in every window.
Measured on 2026-12-28: what the analysis page puts under **"Problems"**, and the changes made to it.

## What was wrong

1. **The SKAB report counted every card.** The page has two groups: *Problems* and *Changes to review*. Counting only the
   problems, 18 of 33 healthy windows were flagged, not 33.
2. **A known answer was not used.** The system already checks whether the reference files differ from each other as much as the
   new file differs from them ([reference-variation.md](reference-variation.md)). It wrote a sentence, but the card stayed
   under "Problems".
3. **A bug.** A shift larger than "the reference's highest minus lowest value" is always a problem. The code took this range
   from the widest single reference file, not from all of them together. With five files at slowly rising levels it compared
   with 0.27 instead of 0.94. With one reference file both are the same, so it had not shown before.

## The rule

A distribution shift is a change to review when the references show one as large among themselves and nothing else points to
the sensor. It stays a problem when it is larger than the whole range of all references, or when a fixed probe supports
another mechanism than an offset, such as a unit error. No threshold was added, no card is removed, and at least three
references are needed. The rule was written down before it was run; the bug (3) was found afterwards, on the quiet recording.

The same was then done for two more answers the page already gave as a sentence, with the same two conditions:

- **the sensors moved together** the way they do in the references (at least two of them, [sensor-twin.md](sensor-twin.md));
- **the sensor is at its usual level** for its hour, weekday or mode ([context-profiles.md](context-profiles.md)). The mode
  column itself counts as a change when the sensors that follow the mode are all at their usual level in it: the machine only
  ran longer in one mode.

And one silence was ended: when sensors that go together in the references no longer do, and the data cannot tell which of
them changed, the page now shows **one change to review** for the group. Before, the result was green.

## Results

Tool: `tools/page_windows.py` and `tools/page_problems.cjs`. "Before" is the page as it was, "after" has all of the changes.

| Files | A problem is shown: before | After |
|---|---|---|
| SKAB, five other runs as references: healthy windows | 18/33 (38–70%) | 8/33 (13–41%) |
| SKAB, the same: fault windows | 32/33 (85–99%) | 25/33 (59–87%) |
| SKAB, recording without a fault (18 files, not looked at before) | 18/18 (82–100%) | 7/18 (20–61%) |
| SKAB, the run as its own reference (two files, so the rule cannot act): healthy, fault | 20/32, 32/33 | 20/32, 32/33 |
| Generated, coupled machine: healthy files | 4/30 (5–30%) | 1/30 (1–17%) |
| Generated, coupled machine: only the process moved | 21/30 (52–83%) | 1/30 (1–17%) |
| Generated, coupled machine: the faulty sensor is under "Problems" | 278/390 (67–76%) | 263/390 (63–72%) |
| Generated, coupled machine: exactly the faulty sensor | 224/390 (52–62%) | 242/390 (57–67%) |
| Generated, separate sensors: healthy files | 0/30 (0–11%) | 0/30 (0–11%) |
| Generated, separate sensors: the faulty sensor is under "Problems" | 273/360 (71–80%) | 272/360 (71–80%) |
| UCI, three references: planted faults found under "Problems" | 48/66 | 54/66 |
| UCI, the same: column flags on unmodified windows | 109 | 95 |

Generated files: groups 2530–2559, faults as in [methods.md](methods.md). They were unused before the first rule. With the first
rule alone, 19 of the 30 process changes were still problems; the two other answers were added after seeing that. So the final
rules were run once on fresh groups, and nothing was changed afterwards:

| Fresh files (groups 2590–2619) | Before | After |
|---|---|---|
| Coupled machine: healthy files | 6/30 (10–37%) | 1/30 (1–17%) |
| Coupled machine: only the process moved | 18/30 (42–75%) | 0/30 (0–11%) |
| Coupled machine: the faulty sensor is under "Problems" | 294/390 (71–79%) | 280/390 (67–76%) |
| Coupled machine: exactly the faulty sensor | 228/390 (54–63%) | 261/390 (62–71%) |
| Separate sensors: healthy files | 0/30 (0–11%) | 0/30 (0–11%) |
| Separate sensors: the faulty sensor is under "Problems" | 276/360 (72–81%) | 276/360 (72–81%) |

A machine with a mode column, small faults (groups 2560–2589, on which the mode column was fixed): healthy files 1 → 0 of 30,
machine ran longer in one mode 21 → 0 of 30, fault files 24 → 23 of 120.

**The new change to review** ("no longer fit together") was shown in 54 of the 74 fault files of this last set that the page had
called clean. In files without any fault the page had called clean it appeared in 0 of 113 healthy files and 0 of 12 process changes
(all generated sets together).

On the same SKAB windows three sigma flags 21 of 33 fault windows and 7 of 33 healthy ones. AegisFlow is now at 25 and 8. With
33 runs this difference is not proven; what is shown is that it no longer flags everything.

## The price

- 7 SKAB fault windows and 15 of 390 generated faults (14 of 390 on the fresh groups) are no longer under "Problems". Their
  cards are under "Changes to review", with the sentence that explains why.
- With one or two references nothing changes. Give the analysis at least three, recorded at different times.

## Limits

The SKAB runs had been seen before the rule was written, and the quiet recording was seen before the bug was fixed, so the
SKAB rows are not unseen-set results. Of the generated sets only groups 2590–2619 were unseen by the final rules, and they come
from the same generator as the others. A healthy trend that leaves the range of
all references is still a problem: from the numbers alone it looks like a drifting sensor.

## Reproduce

```bash
PYTHONPATH=src python3 tools/page_windows.py generated > windows.json   # or: second, modes, skab <folder>, quiet <folder>
node tools/page_problems.cjs windows.json > cases.json
node tools/page_problems.cjs --markdown cases.json
```
