# Which evidence layer finds which fault

One command plants every fault kind of the challenge mode in fresh synthetic files and counts what each evidence layer
of the analysis names, alone and together. It answers the question "does the combination add anything, or would one
check do?" with paired counts and a significance test.

Measured on 2026-12-25 at normal sensitivity. Tool: [`tools/layer_benchmark.cjs`](../../tools/layer_benchmark.cjs),
test: `tools/test_layer_benchmark.cjs`.

```bash
python3 apps/local/workbench.py --state-dir /tmp/aegis-bench --port 8799   # its own state folder
AEGIS_BASE=http://127.0.0.1:8799 node tools/layer_benchmark.cjs 20261228 30 > layers.json
node tools/layer_benchmark.cjs --markdown < layers.json
```

## Set-up

- **Files.** 30 groups (3000–3029, outside every evaluation corpus). For each group
  `aegisflow_dr.hypotheses_eval.scenario(group, "clean")` gives a reference (400 records) and a healthy new file
  (400 records) of three sensors.
- **Faults.** Each healthy file is analysed once unmodified and once per fault kind (offset, unit, noise, stuck, gap,
  scattered empties, spike, drift): 30 × 8 = 240 planted files and 30 unmodified ones. Sensor, size and start come from
  the seed, and the fault is planted by `chInject` of `apps/local/challenge.js`, the same code as the page's challenge
  mode. The sizes are the challenge's: offset 1–3 sd, unit ×10, noise 2–4× sd, gap and scattered 40/80/120 empty
  values, spikes 3/6/10 of 8 sd, drift 1–3 sd over the rest of the file.
- **Layers.** Every analysis runs all layers together, as the page does. The output is then counted per layer:

| Layer | What it contains |
| --- | --- |
| Reference only | comparison with the reference (distribution, schema, empty share) and its mechanism probes |
| In-file only | the file's own checks (spike, stuck run, empty share, level shift, time order) |
| Segments only | the change point and the slow-drift test inside the file |
| All (AegisFlow) | the union: what the analysis page shows |

- **Counting, per sensor.** In a planted file the planted sensor is a true positive when the layer names it; any other
  sensor it names is a false positive. In an unmodified file every named sensor is a false alarm. Specificity and MCC
  count every unplanted sensor as a negative. Intervals are 95% Wilson intervals. The paired test is an exact McNemar
  test on the same 240 cases.

## Results, seed 20261228

**Planted sensor found (recall), by fault and layer**

| Fault | Reference only | In-file only | Segments only | All (AegisFlow) |
|---|---|---|---|---|
| offset | 23/30 | 7/30 | 30/30 | 30/30 |
| unit | 30/30 | 30/30 | 30/30 | 30/30 |
| noise | 13/30 | 21/30 | 30/30 | 30/30 |
| stuck | 30/30 | 11/30 | 30/30 | 30/30 |
| gap | 20/30 | 2/30 | 0/30 | 21/30 |
| scattered | 24/30 | 0/30 | 0/30 | 24/30 |
| spike | 0/30 | 30/30 | 2/30 | 30/30 |
| drift | 12/30 | 0/30 | 28/30 | 28/30 |

**Pooled over all planted and unmodified files** (95% Wilson interval in brackets; sensor-level counts)

| Layer | Recall | Precision | Specificity | F1 | MCC | False alarms on unmodified files (sensors) | Unmodified files with any alarm |
|---|---|---|---|---|---|---|---|
| Reference only | 63% (152/240) [57.1–69.2%] | 100% | 100% | 0.78 | 0.74 | 0/90 [0.0–4.1%] | 0/30 |
| In-file only | 42% (101/240) [36.0–48.4%] | 100% | 100% | 0.59 | 0.58 | 0/90 [0.0–4.1%] | 0/30 |
| Segments only | 63% (150/240) [56.2–68.4%] | 100% | 100% | 0.77 | 0.73 | 0/90 [0.0–4.1%] | 0/30 |
| All (AegisFlow) | 93% (223/240) [89.0–95.5%] | 100% | 100% | 0.96 | 0.95 | 0/90 [0.0–4.1%] | 0/30 |

**All layers against each layer alone** (exact McNemar test on the same planted cases)

| Layer alone | Only all found | Only the layer found | p |
|---|---|---|---|
| Reference only | 71 | 0 | < 0.001 |
| In-file only | 122 | 0 | < 0.001 |
| Segments only | 73 | 0 | < 0.001 |

**Start of a step fault (offset, unit):** a strong change point on the planted sensor in 60/60 files; within 5 records of the true start in 58/60; error median 0 records, p95 4.0.

**Time per analysis** (four local requests in parallel, 270 analyses): median 319 ms, p95 1173 ms.

## Same run, second seed (40000000)

The same 30 groups with other sensors, sizes and starts.

**Pooled over all planted and unmodified files** (95% Wilson interval in brackets; sensor-level counts)

| Layer | Recall | Precision | Specificity | F1 | MCC | False alarms on unmodified files (sensors) | Unmodified files with any alarm |
|---|---|---|---|---|---|---|---|
| Reference only | 63% (151/240) [56.6–68.8%] | 100% | 100% | 0.77 | 0.74 | 0/90 [0.0–4.1%] | 0/30 |
| In-file only | 46% (111/240) [40.1–52.6%] | 100% | 100% | 0.63 | 0.61 | 0/90 [0.0–4.1%] | 0/30 |
| Segments only | 64% (153/240) [57.5–69.6%] | 100% | 100% | 0.78 | 0.74 | 0/90 [0.0–4.1%] | 0/30 |
| All (AegisFlow) | 93% (223/240) [89.0–95.5%] | 100% | 100% | 0.96 | 0.95 | 0/90 [0.0–4.1%] | 0/30 |

**All layers against each layer alone** (exact McNemar test on the same planted cases)

| Layer alone | Only all found | Only the layer found | p |
|---|---|---|---|
| Reference only | 72 | 0 | < 0.001 |
| In-file only | 112 | 0 | < 0.001 |
| Segments only | 70 | 0 | < 0.001 |

The per-fault table of the second seed differs by at most 5 cases a cell; the pooled recall of the union is again 223
of 240.

## Reading

- **No layer is enough alone.** Each layer alone finds 42–64% of the planted faults; together they find 93%. In both
  seeds every fault that one layer finds is also in the union (by construction), and the union finds 70–122 faults
  that a given layer misses, with no case the other way (McNemar p < 0.001 for each layer).
- **The layers split the work by fault kind.** Spikes are found almost only by the in-file checks (30/30, the
  reference comparison 0/30). Scattered empties are found only by the reference comparison. Offsets and drift are found
  most reliably by the change point and drift test. This is why the analysis keeps all three.
- **Start of a step fault.** For offsets and unit errors a strong change point was on the planted sensor in 60/60
  files; the start was within 5 records in 58/60 in both seeds (p95 error 3–4 records).
- **What is missed.** All 17 misses of the union, in both seeds, are faults at the smallest size: 40 empty values
  (10% of the file) as one gap or scattered, and 1 sd drifts. 40 of 400 is exactly the reference comparison's limit
  (an increase of more than 10 percentage points of empty share), so it is not flagged by design; the in-file check
  starts at 20%. The limits were set before this benchmark and were not changed after it.
- **No false alarm in 90 sensors** of the unmodified files ([0–4.1%] at 95%). The healthy files come from the same
  generator as their reference, so this is the easy case. On real data the analysis reports much more (see
  [the real-data trial](real-data-uci-air-quality.md)); this benchmark says nothing about precision on plant data.
- **Time.** Each analysis is four local requests in parallel; median 306–319 ms on this laptop (p95 0.4–1.2 s; the
  slower p95 was measured while the browser was in use).

## What this is not

- Not a comparison with a learned model: the project has no trained model to compare (the local language model only
  writes advice and is measured in [model-contribution.md](model-contribution.md)).
- Not an unseen-data number for the checks' design: the fault kinds and sizes are the challenge mode's, and the checks
  were built for these mechanisms.
