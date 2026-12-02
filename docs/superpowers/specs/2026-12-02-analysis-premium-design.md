# Design: a presentation-grade analysis page

## Intent

The analysis page works, but it reads as a technical form: browser-default file pickers, no chart, findings as dense
text with internal identifiers (obs-1, competitors), and no visual summary. The owner presents it soon and asked for a
comprehensive, professional, prestigious result. A viewer should understand the outcome in five seconds and the
evidence in thirty.

## What changes (all on `/analyze`; no engine change)

1. **Hero and stepper.** The title, a one-line promise, and five steps with live state: Files, Compare, Explain, AI
   comment, Report. The generic four-cell page guide is hidden on this page, because the hero says the same.
2. **Upload zones.** Two drop zones (reference, new file) that also open the file picker on click or keyboard. Chosen
   files show as chips with their size. The examples become cards with an icon, a name and what was injected.
3. **Verdict hero.** A large status mark, the headline and four tiles: inconsistencies, checks passed of run, records
   (reference → new) and columns. Identifiers move to a collapsible "Technical identity" block.
4. **Health matrix.** Columns × {schema, empty values, distribution}, plus a file row {records, sampling interval,
   freshness}. Each cell is ok, changed, not run (with reason as its label) or not applicable. Icons and text, not only
   colour.
5. **Finding cards.** A plain-language headline computed from the finding ("Values about 10 times larger", "Empty
   values 0% → 25%"), metric chips (before → after), a chart, the best supported explanation with its key measurement,
   and a "Technical details" disclosure that keeps the full candidate cards, competitors and the bin chart.
6. **Charts, drawn in the browser from the chosen files.** For a numeric column: the new series as a line, the
   reference as a faint line, the reference band (mean ± 3 sd) shaded, empty cells marked with a distinct shape on the
   axis, and a text summary under it. For a row-count change: two bars. Series over 600 points are reduced with min/max
   buckets so spikes survive. The files are parsed in the page only for drawing; every judgement still comes from the
   server's checks.
7. **AI comment card.** The ranked suggestions with a mark for each: also supported by the probes, or suggested only by
   the model. The Judge verdict is a badge.
8. **Report.** The print layout gains a cover band and keeps the tiles, matrix, findings with charts, and limits.

## Rules kept

TR/EN, 375 px to desktop, keyboard access (drop zones are labels of the real inputs; disclosures are `<details>`),
reduced motion, CSP `style-src 'self'` (SVG presentation attributes only), text-only rendering of file content, honest
wording (fixed-rule differences, candidates are not causes, model advisory, examples synthetic).

## Approaches considered

| Approach | Trade-off |
|---|---|
| **Extend the current page with pure, tested model functions and SVG drawing (picked)** | Consistent with the codebase; no dependency |
| Add a chart library | Faster charts, but a new dependency, CSP and offline concerns |
| A separate presentation page | Duplicates the analysis; two things to keep correct |

## Done when

The five examples and a person's own files show the hero, tiles, matrix, charts and readable findings in TR and EN on
desktop and 375 px; the print view carries them; all tests and CI pass.
