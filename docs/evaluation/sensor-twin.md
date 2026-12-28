# Sensor twin: which sensor is it, and what if?

When the load of a machine rises, current, temperature and pressure all move, and every check of a single sensor sees a
change. When one sensor drifts away, only that one moves. The sensor twin (`aegisflow_dr.twin`) tells the two apart: it
learns from the references what each sensor should read given the others, and compares that with the new file.

It is a **data twin of the sensors, not a digital twin of a plant**. It knows how the sensors went together in the
reference files. It knows no physics, no equipment and no cause.

## How it works

| Step | Rule |
|---|---|
| Model | Least squares from up to 4 related sensors (whole-reference \|r\| ≥ 0.5); squares of the inputs are added when they cut the held-out error by 5% or more |
| Is there a twin? | Predictions of held-out references must explain at least 50% of the variance; otherwise the page says "no twin" and why |
| Departure | Two or more windows in a row whose root mean square gap is above 1.5 times the largest held-out window of the references |
| Not judged | Records whose inputs lie outside the range of the references (plus 10%) |
| Which sensor | Each departing sensor is left out in turn. If the others then agree again, for exactly one sensor, that one is singled out. This takes at least three related sensors |
| What if | The slope between the levels of two sensors in the references, only inside the range the references showed |

A departure is evidence. It is never counted as a problem. When no other finding names the sensor singled out, the result
and the history say "1 change to review".

## Measurement

Measured on 2026-12-27. Module: [`aegisflow_dr.twin_eval`](../../src/aegisflow_dr/twin_eval.py), tests: `tests/test_twin.py`
and `tests/test_twin_eval.py`.

```bash
PYTHONPATH=src python3 -m aegisflow_dr.twin_eval --jobs 4
```

40 generated machines (groups 1380–1419), three healthy reference files each, 400 records per file. One load drives three
sensors; humidity goes its own way. Intervals are 95% Wilson intervals.

| Variant | Twin departs | Faulty sensor isolated | Another sensor isolated | Per-sensor layers | First window minus true start (median) |
|---|---|---|---|---|---|
| clean | 0/40 [0–9%] | – | 0/40 [0–9%] | 22/40 [40–69%] | – |
| process | 0/40 [0–9%] | – | 0/40 [0–9%] | 37/40 [80–97%] | – |
| offset_0.5 | 40/40 [91–100%] | 40/40 [91–100%] | 0/40 [0–9%] | 21/40 [38–67%] | 3 |
| offset_1 | 40/40 [91–100%] | 40/40 [91–100%] | 0/40 [0–9%] | 27/40 [52–80%] | -33 |
| offset_2 | 40/40 [91–100%] | 40/40 [91–100%] | 0/40 [0–9%] | 40/40 [91–100%] | -44.5 |
| stuck | 40/40 [91–100%] | 40/40 [91–100%] | 0/40 [0–9%] | 35/40 [74–95%] | -18.5 |
| both | 40/40 [91–100%] | 40/40 [91–100%] | 0/40 [0–9%] | 28/40 [55–82%] | -34 |
| alone | 0/40 [0–9%] | 0/40 [0–9%] | 0/40 [0–9%] | 40/40 [91–100%] | – |
| curved_clean | 0/40 [0–9%] | – | 0/40 [0–9%] | 14/40 [22–50%] | – |
| curved_process | 0/40 [0–9%] | – | 0/40 [0–9%] | 37/40 [80–97%] | – |
| curved_offset_1 | 40/40 [91–100%] | 40/40 [91–100%] | 0/40 [0–9%] | 35/40 [74–95%] | -32.5 |

The variants:

- *clean*: nothing changed. *process*: the load rises by one standard deviation, all sensors are right.
- *offset_0.5*, *offset_1*, *offset_2*: one sensor reads that many standard deviations higher from a random record on.
- *stuck*: one sensor holds its value, with its usual noise. *both*: the process change and an offset of 1 together.
- *alone*: humidity reads 2 standard deviations higher.
- *curved_…*: the same on a machine whose pressure follows the load along a curve.

The last column is negative because a window of 60 records already contains the fault when it starts before it. It says
where the first window starts, not that a fault was foreseen.

What it shows:

- **The twin singled out the faulty sensor in every file where that sensor has a twin, and blamed no healthy one.**
- **A process change is not taken for a fault.** The per-sensor checks flagged something in 37 of 40 such files, the twin
  in none. This is what the twin adds.
- **A sensor that nothing follows has no twin** (*alone*, 0 of 40). The per-sensor checks found all of those.
- **The per-sensor column is noisy here**: they flagged something in 22 of 40 clean files, because the load wanders.

### What if

"Common" compares the answer with a new file in which the load itself moved. "Valve" compares it with a file in which only
the current was moved, by one standard deviation, and the load stayed.

| What if | Median error (sd) | Error of "nothing changes" (sd) | Real level inside the interval |
|---|---|---|---|
| common | 0.02 | 1.20 | 59/80 [63–82%] |
| valve | 0.99 | 0.15 | 0/80 [0–5%] |

- **When the common cause moves, the answer is close**: 0.02 standard deviations off, against 1.20 for "nothing changes".
- **The interval is too narrow.** It held the real level in 59 of 80 answers, not in 95%. It covers the slope only, not the
  scatter of a new file, so the page calls it "uncertainty of the slope" and names no percentage.
- **When somebody moves one sensor by hand, the answer is wrong** (0 of 80). The references cannot show this difference.
  The page says so under every answer.

## The earlier runs

1. Groups 1300–1339: the same picture for the faults, but the real level lay inside the interval in only 9 of 80 answers.
   The slope came from single records, whose noise makes it too flat. It now comes from means of 20 records.
2. Groups 1340–1379: the curved machine was added. The twin was a straight line only and blamed the healthy pressure
   sensor in 11 of 40 process changes. It may now follow a curve. In this run *offset_0.5* was singled out in 35 of 40.
3. Groups 1380–1419: the table above. Nothing was changed after it.

## Limits

- Generated data only, and the machine was written by the same authors as the twin. This is a best case. No real plant
  with several related sensors and known faults has been measured.
- The curved machine is a parabola, which is the shape the model can follow. Other shapes were not measured.
- Two sensors that fail together can hide each other or leave the question open. The page then says that these data
  cannot tell which one changed. Since 2026-12-28 this is a change to review in the result box, not only a line in the twin's
  own box ([moving-process.md](moving-process.md)).
- An ageing machine, whose sensors go together differently than before, looks like a faulty sensor.
- At most 8 sensors are looked at. The page says how many were left out.
- The demo files `docs/demo/sentetik_ikiz_*.csv` come from the same generator (group 43, not part of the measurement). The
  group was chosen because no single-sensor check flags the offset.
