# Small gaps, uneven clocks and the ways people write a table

Three weak spots found on 2026-12-27 by giving the system files a visitor might bring.

## 1. Files that were read wrongly

The engine reads plain decimals, empty cells and ISO 8601 time stamps. A column written another way became *text*, and a
text column is not compared as a sensor. **A shift of +4 on a sensor written as `2.071230e+01` gave "no problem".**

The same machine, healthy and with +4 on `temp_c`, was written in 17 ways and compared with references written the same
way. The findings must equal those of the plain file.

| Written as | Before | Now |
|---|---|---|
| ISO time, plain decimals; semicolons and decimal commas; a space after the comma | same findings | same findings |
| `2.071230e+01`; 16–17 decimals, as Python writes them | **no finding at all** | same findings |
| Unix seconds | the healthy file was flagged too | same findings |
| `01.01.2026 20:00`, with seconds, `01/01/2026`, `01/13/2026`, `2026/01/01` | no time column | same findings |
| `NaN`, `null`, `NA`, `-` in 20 of 400 cells | "wrong type" | read as empty |
| Time of day only | no time column | no time column |
| `20.71 C` | no finding, nothing said | still not compared, and the page says so |

`aegisflow_dr.tabular` now rewrites these columns, and the page lists everything it rewrote. When day and month could be
either, it takes the order that keeps the records closest together in time, day first when both are equal, and says which.
22 further odd files (one record, reversed, a column missing, all empty, all zero, ...) ran through every step without
an error.

## 2. Small gaps and uneven clocks

- **Empty values.** A rise of more than 10 percentage points was needed, so 40 empty values in 400 records passed in
  silence. A smaller rise now counts too when the references hardly ever lose the value: at least 10 empty records, more
  than 2 points above the references' share and more than 3 times that share.
- **Uneven time steps.** From 5 steps on that are at least 40% off the usual step, and no gaps, the clock is irregular.
  Like spikes, they are compared with the references' own.

Both rules were written down before the first run. Groups 2430–2529, not used before, 100 files of each kind:
`PYTHONPATH=src python3 -m aegisflow_dr.small_gaps_eval --jobs 5`

| New file | Flagged before | Flagged now | Another column flagged |
|---|---|---|---|
| run_10 | 0/100 | 100/100 (96–100%) | 0 |
| run_20 | 0/100 | 100/100 (96–100%) | 0 |
| run_40 | 0/100 | 100/100 (96–100%) | 0 |
| run_80 | 100/100 | 100/100 (96–100%) | 0 |
| scattered_10 | 0/100 | 100/100 (96–100%) | 0 |
| scattered_20 | 0/100 | 100/100 (96–100%) | 0 |
| scattered_40 | 0/100 | 100/100 (96–100%) | 0 |
| scattered_80 | 100/100 | 100/100 (96–100%) | 0 |
| late_3 | 0/100 | 99/100 (95–100%) | 0 |
| late_5 | 0/100 | 100/100 (96–100%) | 0 |
| late_10 | 0/100 | 100/100 (96–100%) | 0 |
| clean | 0/100 | 0/100 (0–4%) | 0 |
| jitter_new | 0/100 | 0/100 (0–4%) | 0 |
| jitter_both | 0/100 | 0/100 (0–4%) | 0 |
| gappy | 0/100 | 0/100 (0–4%) | 0 |
| gappy_more | 0/100 | 0/100 (0–4%) | 0 |

`run`: that many empty values in a row; `scattered`: anywhere; `late`: records stamped half a step late; `jitter`: every
stamp off by up to 15%; `gappy`: references and new file lose 3% each, `gappy_more`: the new file 5%. The rules count, so
100% says that the sizes lie beyond the limits, not that every gap of a real plant would be found.

## 3. What moved in earlier measurements

Every measurement that can meet a small gap was run again with its own tool and seeds.

| Measurement | Before | Now |
|---|---|---|
| Layer benchmark, both seeds: planted faults found | 223/240, 223/240 | 238/240, 239/240 |
| Layer benchmark: unmodified files with a false alarm | 0/30 | 0/30 |
| Challenge, seed 53000000: found, rightly explained | 231/240, 201/240 | 240/240, 211/240 |
| Challenge, seed 50000000: found | 224/240 | 240/240 |
| UCI, unmodified windows: problem cards | 131 | 162 |
| UCI, the same with shared outages put together | 90 | 95 |
| UCI, unmodified windows: columns under "Problems" | 121 | 149 |
| UCI, planted faults found, problems (one reference) | 90/120 | 80/120 |
| UCI, planted faults found, with the second looks (one reference) | 94/120 | 84/120 |
| UCI, planted faults found, with the second looks (three references) | 60/66 | 55/66 |

**The price is on the real data.** 27 of the 31 new cards come from three windows in which the station's whole
sensor device was silent for 14, 24 and 25 hours, which is a real loss of data. A fault planted on a column that is flagged anyway
counts as missed, so the count of planted faults falls although their own cards are still there. The challenge seeds had
been seen before, so their new numbers are not unseen-set results.
