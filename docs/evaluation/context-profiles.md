# Context profiles: usual for this hour, weekday or operating mode

The fixed comparison puts all reference values of a sensor into one distribution. When the level follows the time of day
or an operating mode, a fault can hide inside the normal swing, and a healthy file that covers another part of the day
looks changed. The context profile learns the usual level per hour, weekday, month or mode from the same references and
compares the new file at the same hour or in the same mode. It is shown beside the fixed comparison and replaces nothing.

Measured on 2026-12-27. Modules: [`aegisflow_dr.profiles`](../../src/aegisflow_dr/profiles.py) and
[`aegisflow_dr.profiles_eval`](../../src/aegisflow_dr/profiles_eval.py).

```bash
PYTHONPATH=src python3 -m aegisflow_dr.profiles_eval --jobs 8
```

## How it decides

- **A pattern has to repeat.** An hour counts when the references show it on two days or more, a weekday in two weeks,
  a month in two years, a mode in two separate stretches.
- **It has to help.** Each reference file is predicted from the others. A context is used only when it cuts that error by
  10% or more, and a second one only when it does so again.
- **It has to last.** The median difference in a window must exceed 1.5 times the largest one seen in the references, in
  two windows in a row.
- **It says what it cannot judge.** Hours, days or modes that the references hardly show are named and left out.

## Set-up

40 groups (1600–1639, not used before), 20 new files each, 800 files. `temp_c` follows a daily cycle, a weekend, an
operating mode or nothing; `flow_lpm` never follows anything. The fixed layers are the reference comparison, the in-file
checks and the change point. The rules, sizes and groups were fixed before the first run.

- `part`: healthy, but only eight hours of the day, only a weekend, or 95% of the time in one mode.
- `offset_1`: `temp_c` reads one reference standard deviation higher from a random record on.
- `labels`: the values are right, but the clock is six hours off or the two mode names are swapped.

Intervals in brackets are 95% Wilson intervals.

## Results

| World | New file | Right answer | Fixed layers name a sensor | Context profile names a sensor | First record named minus true start (median) |
|---|---|---|---|---|---|
| daily | clean | none | 1/40 (0–13%) | 0/40 (0–9%) | – |
| daily | part | none | 4/40 (4–23%) | 1/40 (0–13%) | – |
| daily | offset_0.5 | temp_c | 0/40 (0–9%) | 7/40 (9–32%) | -9 |
| daily | offset_1 | temp_c | 8/40 (10–35%) | 36/40 (77–96%) | -9 |
| daily | part_offset_1 | temp_c | 13/40 (20–48%) | 16/40 (26–55%) | -15.5 |
| daily | labels | temp_c | 0/40 (0–9%) | 32/40 (65–90%) | – |
| weekly | clean | none | 14/40 (22–50%) | 0/40 (0–9%) | – |
| weekly | part | none | 4/40 (4–23%) | 1/40 (0–13%) | – |
| weekly | offset_0.5 | temp_c | 37/40 (80–97%) | 17/40 (29–58%) | -8 |
| weekly | offset_1 | temp_c | 40/40 (91–100%) | 39/40 (87–100%) | -10 |
| weekly | part_offset_1 | temp_c | 0/40 (0–9%) | 28/40 (55–82%) | -15.5 |
| mode | clean | none | 5/40 (5–26%) | 0/40 (0–9%) | – |
| mode | part | none | 3/40 (3–20%) | 0/40 (0–9%) | – |
| mode | offset_0.5 | temp_c | 2/40 (1–16%) | 20/40 (35–65%) | -5 |
| mode | offset_1 | temp_c | 5/40 (5–26%) | 37/40 (80–97%) | -14 |
| mode | part_offset_1 | temp_c | 2/40 (1–16%) | 39/40 (87–100%) | -15 |
| mode | labels | temp_c | 3/40 (3–20%) | 39/40 (87–100%) | – |
| flat | clean | none | 8/40 (10–35%) | 0/40 (0–9%) | – |
| flat | offset_0.5 | temp_c | 2/40 (1–16%) | 0/40 (0–9%) | – |
| flat | offset_1 | temp_c | 8/40 (10–35%) | 0/40 (0–9%) | – |

What it shows:

- **Hidden faults.** With a daily cycle the fixed layers found 8 of 40 offsets of one standard deviation, the profile 36.
  With an operating mode it was 5 against 37.
- **A wrong clock.** Data shifted by six hours looks normal to the fixed layers (0 of 40). The profile noticed 32.
- **Fewer false alarms.** On the 280 healthy files the fixed layers named a sensor in 39, the profile in 2.
- **Where it is weaker.** Half a standard deviation at hourly resolution: the profile found 17 of 40, the fixed layers 37
  (they also flagged 14 of 40 clean files there). An eight-hour file with an offset: 16 of 40.
- **Without a pattern it says nothing.** The fixed layers stay responsible for those sensors.

The first record it names is that of a window, so it lies before the true start more often than after it.

| World | Only the right context for temp_c | Sensors given a context they do not follow |
|---|---|---|
| daily | 40/40 (91–100%) | 0/80 (0–5%) |
| weekly | 40/40 (91–100%) | 0/80 (0–5%) |
| mode | 40/40 (91–100%) | 1/80 (0–7%) |
| flat | – | 0/80 (0–5%) |

## Limits

- **Generated data, a best case.** The patterns and the faults come from the authors of the module. No labelled real plant
  data was available.
- Every pattern is checked on a reference file that was not learned from. Weekly patterns therefore need three weekly
  files, yearly ones three yearly files. The yearly case is only unit-tested, not measured.
- A mode is recognised only when the file has a column for it with two to six different values.
- A sensor with six or fewer different values is read as a mode and gets no profile of its own.
- The fixed comparison keeps its card. Since 2026-12-28 the card of a sensor at its usual level for that hour or mode is a
  change to review, not a problem, and so is the mode column itself when the machine only ran longer in one mode
  ([moving-process.md](moving-process.md)). The decision stays with the person.
- When a file holds several full cycles of at most 200 records, the change point layer already models the cycle itself.
  The daily files here hold one cycle each.
