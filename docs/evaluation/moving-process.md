# Problems and changes when the healthy process moves

[SKAB](real-data-skab.md) showed the weakest spot of the system: a healthy process that wanders is flagged in every window.
Measured on 2026-12-28: what the analysis page puts under **"Problems"**, and two changes to it.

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

## Results

Tool: `tools/page_windows.py` and `tools/page_problems.cjs`. "Before" is the page as it was, "after" has both changes.

| Files | A problem is shown: before | After |
|---|---|---|
| SKAB, five other runs as references: healthy windows | 18/33 (38–70%) | 8/33 (13–41%) |
| SKAB, the same: fault windows | 32/33 (85–99%) | 25/33 (59–87%) |
| SKAB, recording without a fault (18 files, not looked at before) | 18/18 (82–100%) | 7/18 (20–61%) |
| SKAB, the run as its own reference (two files, so the rule cannot act): healthy, fault | 20/32, 32/33 | 20/32, 32/33 |
| Generated, coupled machine: healthy files | 4/30 (5–30%) | 1/30 (1–17%) |
| Generated, coupled machine: only the process moved | 21/30 (52–83%) | 19/30 (46–78%) |
| Generated, coupled machine: the faulty sensor is under "Problems" | 278/390 (67–76%) | 263/390 (63–72%) |
| Generated, coupled machine: exactly the faulty sensor | 224/390 (52–62%) | 242/390 (57–67%) |
| Generated, separate sensors: healthy files | 0/30 (0–11%) | 0/30 (0–11%) |
| Generated, separate sensors: the faulty sensor is under "Problems" | 273/360 (71–80%) | 272/360 (71–80%) |
| UCI, three references: planted faults found under "Problems" | 48/66 | 53/66 |
| UCI, the same: column flags on unmodified windows | 109 | 99 |

Generated files: groups 2530–2559, not used before, faults as in [methods.md](methods.md).

On the same SKAB windows three sigma flags 21 of 33 fault windows and 7 of 33 healthy ones. AegisFlow is now at 25 and 8. With
33 runs this difference is not proven; what is shown is that it no longer flags everything.

## The price

- 7 SKAB fault windows and 15 of 390 generated faults are no longer under "Problems". Their cards are under "Changes to
  review", with the sentence that the references vary as much.
- With one or two references nothing changes. Give the analysis at least three, recorded at different times.

## Limits

The SKAB runs had been seen before the rule was written, and the quiet recording was seen before the bug was fixed, so the
SKAB rows are not unseen-set results. The generated groups had not been used before. A healthy trend that leaves the range of
all references is still a problem: from the numbers alone it looks like a drifting sensor.

## Reproduce

```bash
PYTHONPATH=src python3 tools/page_windows.py generated > windows.json   # or: skab <folder>, quiet <folder>
node tools/page_problems.cjs windows.json > cases.json
node tools/page_problems.cjs --markdown cases.json
```
