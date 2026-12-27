# Sensors that go silent together are one event

When a device, a cable or a gateway stops, every sensor behind it loses its values. The empty-value checks judge each
column alone, so one outage used to appear as one problem per sensor. `aegisflow_dr.outage` looks at when the values are
missing and puts the findings of one outage together.

## Where the idea came from

On 2026-12-27 the problem cards on the 26 unmodified windows of the [real data](real-data-second-looks.md) were counted
by check: 81 of 131 were about empty values. In three windows the whole sensor device had stopped for a while, and the
page listed 9 or 11 separate problems.

## Rule

- A **silence** is a run of at least 5 empty records of one sensor.
- An **event** is two or more sensors whose silences begin and end together, each within 1 record.
- A finding belongs to the outage when the sensor would pass the empty-value checks without the records of its events.
  A sensor with a further loss of its own stays a separate problem.
- No finding is removed. The page shows one card for the outage, with the single findings inside it. The card says that
  the sensors share the time of the loss, not what stopped.

## Generated files (groups 2130–2229, 100 files of each kind)

Seven sensors, 400 records, silences of 60 to 120 records at seeded places. Run:
`python -m aegisflow_dr.outage_eval --jobs 8`.

| New file | Event as it was | Cards for empty values | Topics after putting outages together | Own loss hidden |
|---|---|---|---|---|
| clean | 100/100 (96–100%) | 0 | 0 | 0/100 (0–4%) |
| device | 100/100 (96–100%) | 700 | 100 | 0/100 (0–4%) |
| module | 100/100 (96–100%) | 300 | 100 | 0/100 (0–4%) |
| jitter | 100/100 (96–100%) | 300 | 100 | 0/100 (0–4%) |
| module_own | 100/100 (96–100%) | 300 | 200 | 0/100 (0–4%) |
| single | 100/100 (96–100%) | 100 | 100 | 0/100 (0–4%) |
| separate | 100/100 (96–100%) | 200 | 200 | 0/100 (0–4%) |
| scattered | 100/100 (96–100%) | 300 | 300 | 0/100 (0–4%) |
| staggered | 100/100 (96–100%) | 300 | 300 | 0/100 (0–4%) |

- `device`: all seven sensors at once. `module`: three. `jitter`: as module, each sensor up to one record later.
- `module_own`: as module, and one of the three has a second loss of its own. It stays apart.
- `single`, `separate`, `scattered` (values lost at random) and `staggered` (three sensors stop 10 records after each
  other) share no event, and none is reported.

**First run** (groups 2030–2129, shortest silence 3 records): the grouping was the same, but 30 of 100 `scattered` files
got an event by chance. Short runs of values lost at random coincide now and then. The shortest silence became 5 records,
and the table comes from new groups.

## Real data (UCI Air Quality, 26 unmodified windows)

| | Before | With shared outages |
|---|---|---|
| Problems to read, all windows | 162 | 95 |
| Problems to read, median per window (largest) | 5 (16) | 3.5 (7) |
| Of these, about empty values | 112 | 45 |

Measured again after the rule for small gaps ([small-gaps.md](small-gaps.md)); before it the problems to read fell from 131
to 90.

- Findings were put together in 14 of the 26 windows. The groups follow the way the station is built: the nine channels
  of the sensor device stop together, and the reference analysers stop together.
- 24 of the 45 left are one analyser (NMHC) that gave few or no values for most of the year.
- **A single failure is not hidden.** One sensor lost 48 hours in 165 planted cases. It was never put into a shared
  outage (0 of 165, 0–2%). In 155 of them the loss was large enough to be flagged at all.

Tool: `tools/real_data_outages.py`. The data is not committed.

## Limits

- The idea came from this real data, so it is not an unseen test. The generated files were written by the author of the
  rule, with silences that are clearly shared or clearly not.
- Outages shorter than 5 records are not recognised. Sensors that stop one after another are not put together.
- Two sensors that fail for different reasons at the same moment and return at the same moment would read as one event.
- Values replaced by a code such as -200 count as empty only after they are blanked.
- A row that is missing altogether is a gap in time, which has its own check.
