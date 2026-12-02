# Presentation-grade analysis page — implementation plan

**Spec:** `docs/superpowers/specs/2026-12-02-analysis-premium-design.md`. Executed inline by the author (the owner asked
for continuous work).

## Pure functions (in `apps/local/sensor.js`, exported, tested in `test_sensor.cjs` first)

- `saParseCsv(text) -> {header, rows}`: RFC 4180 quotes, CRLF, a leading BOM; blank trailing line ignored.
- `saColumn(table, name) -> {values: (number|null)[], empties: number[]}`; a cell is empty when blank after trim;
  non-numeric non-empty cells are `null` but not empty.
- `saStats(values) -> {n, mean, sd}` over finite values (sd population; `n:0` gives `mean:null, sd:null`).
- `saDownsample(values, max=600) -> [{i, v}]`: unchanged when `length <= max`; else per bucket the min and max in index
  order; nulls skipped.
- `saHeadline(finding) -> {key, params}` (`sa.h.*` strings): distribution_shift → `scale` when
  `|log10(cur/base)| >= 0.9` with `params.r` the rounded ratio, else `shift_up`/`shift_down` when the shift is at least
  0.5 baseline sd, else `wider`/`narrower` by sd ratio 1.5/0.8, else `shift`; empty_rate_change → `empty`;
  volume_change → `rows_drop`/`rows_increase`; sampling_interval_change → `interval`; freshness → `late`;
  column_missing/added/role_change → `missing`/`added`/`role`; a profile observation → `profile.<check>`.
- `saHealth(comparison, refHeader, curHeader) -> {columns: [{name, schema, empty, distribution}], file: {volume,
  sampling, freshness}, counts: {ok, changed, skipped}}`; each cell `{state: ok|changed|skipped|na, reason?}`.
- `saSteps({busy, result, ai}) -> [{key, state: todo|active|done}]` for files, compare, explain, ai, report.

## Browser

Hero, drop zones, example cards, verdict tiles, matrix, finding cards with `saLineChart` / `saBarsChart` (SVG via
`svgEl`), AI card, print layout. Strings `sa.*` in both languages.

## Verification

Node and Python suites, coverage, hygiene; browser on five examples, own files (missing column), TR/EN, 375 px,
keyboard, print rules applied on screen; then review, PR, CI, merge.
