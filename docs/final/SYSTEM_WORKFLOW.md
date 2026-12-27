# System workflow

What happens, step by step, when a person checks a sensor file in the local app (`apps/local/workbench.py`,
127.0.0.1:8765). Everything runs on the person's computer; no file leaves it.

## 1. Input

The person gives one or more reference files (known good) and the new file. Limits: 100,000 rows, 40 columns, 5 MB per
file after conversion; at most five reference files. The page reads the files in the browser and sends them to the
local server as base64 JSON with a per-session bearer token.

## 2. Fixed checks (server, deterministic)

Four requests run side by side:

| Request | Code | What it measures |
|---|---|---|
| `/api/baselines/compare` | `aegisflow_dr.baseline` | schema, empty share, distribution (PSI) and volume against the references |
| `/api/baselines/investigate` | `aegisflow_dr.hypotheses` | which fault mechanism fits (unit change, calibration offset, stuck, dropout ...) and what it would take to fix |
| `/api/profile` | `aegisflow_dr.profiling` | spikes, level shifts and gaps inside the file, at the chosen sensitivity |
| `/api/baselines/segments` | `aegisflow_dr.segments` | change point (Gaussian mean/variance split after removing the references' cycle), step or gradual, drift slope (Theil-Sen) |

The page turns these into one verdict: red when a problem is found, yellow when only changes to review are found
(a level that moved inside the file, or two related sensors out of step), green otherwise. Green never means "the data
is correct": it means none of the checks that ran found a difference.

## 3. Agent run (36 roles)

The same files go to `/api/agents/run`. The coordinator (A01-A06) plans the run and routes up to 16 specialists in a
sensor analysis. Specialists call only the tools the registry allows (`docs/final/AGENT_CATALOG.md`). Notable ones:

- **A20** reports the change points and drifts of `segments.describe`, which part of the file a distribution shift comes
  from, whether the references differ from each other as much, and whether the sensor keeps the usual level of its hour,
  weekday or operating mode.
- **A21** compares sensor pairs that move together in the references: a correlation that broke, and since increment 105
  the lag at which they move together. If the best lag moved by at least 2 records and the correlation at the new lag is
  at least 0.1 higher than at the references' lag, it reports a timing shift (`a21.lag`): one sensor's clock or sampling
  may have shifted. No fixed check sees this. A pair that was related only by chance is not judged. A21 also says from
  which record a relation breaks and which sensor does not read what the others say it should (the sensor twin).
- **A28** compares the supported explanations with that twin: the same sensor, another one, or sensors that still go
  together, which points to the process.
- **A24** ranks the fault mechanisms.
- **A27 (Judge)** accepts a claim only if it cites stored evidence and its free-text words are in the allowed list.
- **A30** proposes a correction only for a strong, verified step: a strong change point that is a step with flat sides,
  or a whole-file shift that every quarter of the file agrees with. Gradual, uncertain, period-mismatch and
  insufficient cases go to a person (`a30.manual`, with the reason). When A21's twin singles out the sensor, the step is
  measured against what the other sensors lead one to expect (`twin_fix`); when that size and the sensor's own level
  disagree, a person decides.
- **A31** tries the correction on a copy in memory and reads the original's SHA-256 before and after.
- **A32** checks that the copy has no new finding.
- **A33** asks a person to approve. Nothing is applied by an agent.

## 4. Approval and the corrected copy (increment 105)

The analysis page shows the proposals under "Önerilen düzeltme / Proposed correction" with A31's and A32's results.
The person approves or rejects each one (`/api/agents/approval`). After an approval, "Make the corrected copy" calls
`/api/corrections/copy` with the run id and the same file:

1. The server checks that the run finished and that the file's SHA-256 is the one the run analysed.
2. It applies only the approved `a30.correction` items (`sensor_team.corrected_copy`).
3. It returns the new CSV and a report: per corrected column the records changed, mean / sd / median before and after
   (and the difference from the reference mean when the baseline is known), that every other column and every record
   before the correction is identical, and the SHA-256 of the original (read before and after) and of the copy.

The person downloads `<name>_duzeltilmis.csv` and `<name>_duzeltme_raporu.json`. The uploaded file is never written;
the server stores nothing.

## 5. History (Geçmiş)

Each analysis is saved with, per sensor, its mean, its state, its distance from the reference mean in reference standard
deviations (`shift`) and the record where its level moved inside the file (`change`). The History page shows:

- a period summary and the list of analyses with the person's review (confirmed / false alarm / checking);
- **sensor health across analyses** (increment 105): one row per sensor over the last 12 analyses made against the
  most used references, coloured by state, with ↕ where the level moved inside a file;
- a **slow drift across files**: a sensor whose distance from the reference grew by at least 0.2 sd in each of its last
  3 analyses, in one direction, ending at 0.5 sd or more. Each single file may pass the checks; the series does not.
- **where the trend is heading**: for a sensor with a trend away from the reference over at least 5 analyses (exact
  Mann-Kendall test; a single jump does not count), the range expected for the next analysis and in about how many
  analyses the sensor reaches a tolerance limit the person picks. It counts analyses, not days, and is not a
  remaining-useful-life estimate (`docs/evaluation/trend-forecast.md`);
- the mean of one sensor over time.

Apart from that panel, these describe past results; they do not forecast.
