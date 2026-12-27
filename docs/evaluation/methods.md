# All methods on the same files

One question decides whether the whole system is worth its size: does it find more than simple methods do, on the same
files and under the same rule? This report runs four common methods and AegisFlow, layer by layer, on 840 generated files.

Measured on 2026-12-27. Module: [`aegisflow_dr.methods_eval`](../../src/aegisflow_dr/methods_eval.py), test:
`tests/test_methods_eval.py`. Isolation Forest and LOF are written in plain Python after the original papers, so the
project needs no new package.

```bash
PYTHONPATH=src python3 -m aegisflow_dr.methods_eval --jobs 8
```

## Set-up

- **Files.** 30 groups (1500–1529, not used before), three healthy reference files and one new file each, 400 records per
  file. No method sees the planted fault.
- **Two worlds.** *Separate*: three sensors that do not depend on each other. *Coupled*: one load drives three sensors, and
  it wanders, so healthy files differ from each other.
- **90 healthy files**: 60 clean ones and 30 in which the process itself changed (the load rose, every sensor is right).
- **750 fault files**: 13 kinds, among them an intermittent fault, a replaced sensor, an offset together with spikes, the
  same offset on two sensors, and a sensor clock that runs late.
- **Found** means: the method names the faulty sensor, and did not already name it in the same file without the fault.
  Isolation Forest and LOF judge whole records; for them the file counts.
- **One rule for the four record methods.** A file is flagged when it has more than twice as many outlying records as any
  reference file judged by the other two, and more than 3.
- **Full** is what the page says with all layers: a sensor whose only findings are level changes, and whose twin agrees, is
  read as part of a process change. The page still lists such changes for review and adds this reading; here they do not
  count as a flagged sensor.

Intervals in brackets are 95% Wilson intervals.

## Results

| Method | Faults found (recall) | Clean files flagged | Process changes flagged | Precision | F1 | Exactly the faulty sensor | Start named, median error in records |
|---|---|---|---|---|---|---|---|
| range | 363/750 (45–52%) | 7/60 (6–22%) | 17/30 (39–73%) | 363/387 (91–96%) | 0.64 | 316/750 (39–46%) | 53 (n=365) |
| three_sigma | 403/750 (50–57%) | 6/60 (5–20%) | 14/30 (30–64%) | 403/423 (93–97%) | 0.69 | 360/750 (44–52%) | 53 (n=395) |
| isolation_forest | 129/750 (15–20%) | 3/60 (2–14%) | 14/30 (30–64%) | 129/146 (82–93%) | 0.29 | – | 101 (n=157) |
| lof | 369/750 (46–53%) | 4/60 (3–16%) | 10/30 (19–51%) | 369/383 (94–98%) | 0.65 | – | 49.5 (n=396) |
| fixed | 562/750 (72–78%) | 14/60 (14–35%) | 24/30 (63–90%) | 562/600 (91–95%) | 0.83 | 471/750 (59–66%) | – |
| segments | 617/750 (79–85%) | 17/60 (19–41%) | 24/30 (63–90%) | 617/658 (92–95%) | 0.88 | 514/750 (65–72%) | – |
| relations | 617/750 (79–85%) | 17/60 (19–41%) | 24/30 (63–90%) | 617/658 (92–95%) | 0.88 | 514/750 (65–72%) | – |
| twin | 653/750 (84–89%) | 17/60 (19–41%) | 24/30 (63–90%) | 653/694 (92–96%) | 0.90 | 533/750 (68–74%) | – |
| full | 740/750 (98–99%) | 11/60 (11–30%) | 6/30 (10–37%) | 740/757 (96–99%) | 0.98 | 564/750 (72–78%) | 2 (n=598) |

| Full against | Only full right | Only the other right | p (McNemar) |
|---|---|---|---|
| range | 396 | 12 | < 0.001 |
| three_sigma | 355 | 15 | < 0.001 |
| isolation_forest | 624 | 13 | < 0.001 |
| lof | 387 | 19 | < 0.001 |
| fixed | 200 | 1 | < 0.001 |
| segments | 147 | 0 | < 0.001 |
| relations | 147 | 0 | < 0.001 |
| twin | 111 | 0 | < 0.001 |

What it shows:

- **The full system found 740 of 750 faults (99%).** The best of the four common methods, three sigma, found 403 (54%).
- **The largest step comes from asking the other sensors.** Without the sensor twin's reading of a process change, the
  same layers find 653, and call 24 of 30 process changes a fault. With it they call 6 of 30 one. Without it the faulty
  sensor was often flagged before the fault was planted, because the healthy level wanders, and that counts as not found.
- **False alarms remain.** The full system still flagged 11 of 60 clean files, more than any of the four common methods
  (3 to 7). All 11 are in the coupled world.
- **It names exactly the faulty sensor in 564 of 750 files (75%).** In the others it also names a healthy one, or misses one.
- **The start is named within 2 records** (median), against about 50 for the methods that count outlying records.

### By world

| Method | Separate: found | Separate: clean flagged | Coupled: found | Coupled: clean flagged |
|---|---|---|---|---|
| range | 228/360 (58–68%) | 0/30 (0–11%) | 135/390 (30–39%) | 7/30 (12–41%) |
| three_sigma | 231/360 (59–69%) | 2/30 (2–21%) | 172/390 (39–49%) | 4/30 (5–30%) |
| isolation_forest | 120/360 (29–38%) | 1/30 (1–17%) | 9/390 (1–4%) | 2/30 (2–21%) |
| lof | 206/360 (52–62%) | 0/30 (0–11%) | 163/390 (37–47%) | 4/30 (5–30%) |
| fixed | 297/360 (78–86%) | 0/30 (0–11%) | 265/390 (63–72%) | 14/30 (30–64%) |
| segments | 360/360 (99–100%) | 0/30 (0–11%) | 257/390 (61–70%) | 17/30 (39–73%) |
| relations | 360/360 (99–100%) | 0/30 (0–11%) | 257/390 (61–70%) | 17/30 (39–73%) |
| twin | 360/360 (99–100%) | 0/30 (0–11%) | 293/390 (71–79%) | 17/30 (39–73%) |
| full | 360/360 (99–100%) | 0/30 (0–11%) | 380/390 (95–99%) | 11/30 (22–54%) |

When the sensors do not depend on each other, the fixed checks and the change point already find all 360 faults, without
a false alarm. The twin adds nothing there. It earns its place only when sensors go together.

### By fault

| Found (faults), flagged (clean, process) | range | three_sigma | isolation_forest | lof | fixed | segments | relations | twin | full |
|---|---|---|---|---|---|---|---|---|---|
| clean | 7/60 | 6/60 | 3/60 | 4/60 | 14/60 | 17/60 | 17/60 | 17/60 | 11/60 |
| process | 17/30 | 14/30 | 14/30 | 10/30 | 24/30 | 24/30 | 24/30 | 24/30 | 6/30 |
| offset | 23/60 | 19/60 | 4/60 | 20/60 | 40/60 | 49/60 | 49/60 | 54/60 | 60/60 |
| unit | 59/60 | 58/60 | 30/60 | 56/60 | 55/60 | 53/60 | 53/60 | 53/60 | 60/60 |
| noise | 59/60 | 58/60 | 27/60 | 56/60 | 54/60 | 53/60 | 53/60 | 53/60 | 59/60 |
| stuck | 1/60 | 0/60 | 2/60 | 20/60 | 54/60 | 52/60 | 52/60 | 52/60 | 60/60 |
| gap | 0/60 | 0/60 | 0/60 | 3/60 | 55/60 | 54/60 | 54/60 | 54/60 | 60/60 |
| scattered | 0/60 | 0/60 | 0/60 | 2/60 | 55/60 | 53/60 | 53/60 | 53/60 | 60/60 |
| spike | 27/60 | 49/60 | 1/60 | 15/60 | 52/60 | 51/60 | 51/60 | 52/60 | 59/60 |
| drift | 33/60 | 42/60 | 6/60 | 42/60 | 38/60 | 53/60 | 53/60 | 53/60 | 58/60 |
| intermittent | 45/60 | 53/60 | 16/60 | 48/60 | 47/60 | 53/60 | 53/60 | 53/60 | 60/60 |
| offset_spike | 39/60 | 49/60 | 7/60 | 32/60 | 52/60 | 52/60 | 52/60 | 52/60 | 59/60 |
| replacement | 40/60 | 40/60 | 9/60 | 32/60 | 13/60 | 37/60 | 37/60 | 51/60 | 60/60 |
| two_offsets | 37/60 | 35/60 | 27/60 | 41/60 | 47/60 | 54/60 | 54/60 | 54/60 | 60/60 |
| clock | 0/30 | 0/30 | 0/30 | 2/30 | 0/30 | 3/30 | 3/30 | 19/30 | 25/30 |

- Missing values and stuck sensors stay inside the usual range, so the record methods hardly see them.
- A late clock is the hardest fault: 25 of 30.
- **The relation layer adds no found fault here.** A broken relation names two sensors, not one, and this count asks for
  one. It did see a broken relation in 12 of the 30 late clocks, and in 1 of 30 process changes.

### Are the common methods treated fairly?

Their limit was fixed beforehand. To check that this did not hold them back, ten other limits were tried afterwards on
the same files, and the one with the best F1 was kept for each method. This favours them.

| With the limit chosen afterwards in its favour | Times the usual count | Found | Healthy files flagged | F1 |
|---|---|---|---|---|
| range | 0.25 | 428/750 (54–61%) | 49/90 (44–64%) | 0.70 |
| three_sigma | 0.25 | 431/750 (54–61%) | 25/90 (20–38%) | 0.71 |
| isolation_forest | 1 | 213/750 (25–32%) | 26/90 (21–39%) | 0.43 |
| lof | 2 | 369/750 (46–53%) | 14/90 (10–24%) | 0.65 |

The best of them then finds 431 of 750 faults and flags 25 of 90 healthy files. The order does not change.

### Root cause and correction

Root cause: first 272/360 (71–80%), among the first three 296/360 (78–86%), abstained 43/360 (9–16%).
Correction of offset and unit: right 58/120 (40–57%), off 1/120 (0–5%), none proposed 61/120 (42–60%).

The root cause was asked for the six kinds of fault that have a mechanism in the catalogue. A correction is right when it
is within 25% of the planted size. In half of the cases the system proposes none and leaves the item to a person.

### Cost

| Method | Time per file (ms) | Peak memory (MB) |
|---|---|---|
| range | 0.0 | 0.0 |
| three_sigma | 0.0 | 0.0 |
| isolation_forest | 13.0 | 0.0 |
| lof | 25.8 | 0.1 |
| fixed | 3.5 | – |
| segments | 512.1 | – |
| relations | 533.2 | – |
| twin | 631.9 | – |
| full | 631.9 | 1.7 |

One run on one computer; times differ between computers. The record methods learn their limits once, which is not counted.
AegisFlow reads the references again with every file, and most of its time goes into the change point. The memory is the
peak of the Python objects of one analysis.

## Limits

- **Generated data, a best case.** The faults, the checks and both worlds come from the same authors, and the coupled world
  is the machine the sensor twin was measured on. No labelled real plant data was available.
- The comparison is with plain versions of four methods, not with tuned or trained ones.
- Every fault has one size. How the result changes with the size is in [fault-size-curve.md](fault-size-curve.md).
- On real data without labels the picture is less clear: [baseline-methods.md](baseline-methods.md).
- The system judges a finished file, so there is no detection delay in time. The error of the named start is given instead.
- The rules, sizes and the number of groups were fixed before the first run. The module was tried on one group outside the
  measurement (9000), and "found" was defined more strictly after that. The table of other limits was added after the first
  run; the other numbers stayed the same.
