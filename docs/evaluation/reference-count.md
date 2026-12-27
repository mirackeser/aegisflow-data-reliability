# How many healthy reference files are enough?

The same new files were judged against 1, 3 and 5 healthy reference files of 400 records each. Groups 2330–2429, not used
before; the question came from groups 1700–1759.

`PYTHONPATH=src python3 -m aegisflow_dr.reference_count_eval --jobs 10`

| References | System | Clean files flagged | Process changes flagged | Faults found | Exactly the faulty sensor |
|---|---|---|---|---|---|
| 1 | full | 64/100 (54–73%) | 59/100 (49–68%) | 398/400 (98–100%) | 71/400 (14–22%) |
| 1 | variation | 64/100 (54–73%) | 59/100 (49–68%) | 398/400 (98–100%) | 71/400 (14–22%) |
| 3 | full | 34/100 (25–44%) | 34/100 (25–44%) | 398/400 (98–100%) | 208/400 (47–57%) |
| 3 | variation | 23/100 (16–32%) | 23/100 (16–32%) | 385/400 (94–98%) | 256/400 (59–69%) |
| 5 | full | 22/100 (15–31%) | 24/100 (17–33%) | 398/400 (98–100%) | 279/400 (65–74%) |
| 5 | variation | 10/100 (6–17%) | 13/100 (8–21%) | 380/400 (92–97%) | 324/400 (77–85%) |

- `full`: a sensor counts as soon as any layer names it, including the yellow "changes to review" of the page.
- `variation`: without a lone distribution shift that lies within the references' own variation
  ([reference-variation.md](reference-variation.md)). On the page the finding stays and gets a sentence.

## What it shows

- **More references mean fewer false flags.** With one reference 64 of 100 healthy files are flagged, with five 22, and 10
  when the references' own variation is asked. One file cannot show how much a healthy sensor wanders.
- **The faults are still found:** 398 of 400 with one, three and five references. With the variation sentence 18 of them
  would be read as usual, which is why the finding is never removed.
- **The right sensor is named more often:** exactly the faulty one in 71 of 400 files with one reference, in 279 with five.

The analysis page now says so when a result with findings rests on fewer than three references. Five is the most it takes.

## Limits

Generated data with one slowly wandering sensor that goes with no other; most false flags are on that sensor. How many
files a real plant needs depends on how much its healthy state changes.
