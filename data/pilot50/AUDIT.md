# Completed pilot audit

All 1,320 planned jobs have a saved report and an `ok`, exit-0 receipt. No report gaps. This audit read saved files only; it made no model calls, network calls or reruns.

## Integrity and coverage

- 50 unique figure IDs; eight generated models plus originals. Available: 390 generated images and 50 originals, 440 total. Ten source-generation refusals: Fable 6, Opus 4. Source receipts confirm all ten refusals.
- All 440 input-image hashes, source-image hashes and dimensions match the frozen plan. Every job references its planned input. All 1,320 reports equal the JSON in their saved replies.
- Receipt and reply usage records name only `openai/gpt-6.2-astra`. Six jobs repeat that same model in their assistant-model lists (five twice, one three times), not different judges.
- Exactly two frozen prompt hashes, also matching their saved source prompts: broad `e6438ff15543fbebfd2ee900a0d60d92dae9c571dbe4169b2c6612bbbc815c19` (880 jobs); focused `d76d5c6d19eeec6f5b83d403f6fa0ba5183ae51a8b96d1025d126c84c4d15b6c` (440 jobs).

## Independent broad-pass recomputation

| Pass | Minor incidents | Major incidents | Uncertain incidents | Uncertain inventories | Labels | Connectors |
|---|---:|---:|---:|---:|---:|---:|
| broad1 | 2,440 | 386 | 272 | 269 / 440 | 23,457 | 8,993 |
| broad2 | 2,465 | 368 | 251 | 276 / 440 | 23,452 | 8,989 |

Uncertain findings stay included: 523 of 5,659 broad incidents (9.2%). The 738 clarity observations remain separate and unscored. These flags and repeat differences are not calibrated confidence intervals or accuracy measurements.

For each image and item type: **rate = averaged affected-item count / averaged estimated inventory**. Count each item at its maximum severity within each broad pass. Do not add minor and major assignment for the same item in a pass. Average the two pass counts before division. Model macro rates average valid per-image rates; a zero denominator is null, not zero. The JSON also supplies separately named pooled rates, which weight images by inventory size.

## Same-row comparison

The eight generated models share **44 available figure IDs**. Each table row uses those same 44 IDs; originals use the same subset. Counts are mean raw incidents per image across two broad passes. Rates are macro percentages of estimated affected labels/connectors, not fractions of incidents.

| Candidate | Minor / major incidents | Labels minor / major % | Connectors minor / major % | Rate n, labels / connectors |
|---|---:|---:|---:|---:|
| original | 7.39 / 0.26 | 12.83 / 0.68 | 11.47 / 0.74 | 44 / 44 |
| gpt-6.1-sol | 4.57 / 0.76 | 5.05 / 1.65 | 17.29 / 4.53 | 44 / 43 |
| gpt-6.2-astra | 3.00 / 0.20 | 3.22 / 0.50 | 14.88 / 0.96 | 44 / 43 |
| gpt-6.2-sol | 4.62 / 0.43 | 4.62 / 0.92 | 16.80 / 1.85 | 44 / 43 |
| gpt-6-luna | 14.08 / 3.56 | 15.98 / 6.50 | 32.21 / 17.17 | 44 / 44 |
| claude-fable-5-2 | 2.56 / 0.05 | 2.40 / 0.14 | 9.49 / 0.11 | 44 / 43 |
| claude-opus-5-5 | 6.06 / 0.84 | 8.62 / 2.01 | 23.80 / 4.76 | 43 / 43 |
| claude-sonnet-5-5 | 5.80 / 1.19 | 11.55 / 3.92 | 26.34 / 8.35 | 43 / 42 |
| claude-haiku-5-5 | 2.24 / 0.26 | 3.33 / 1.16 | 10.34 / 1.21 | 44 / 44 |

Availability is not successful rendering. Both broad reports describe broken-image placeholders for Opus `drawing0162` and Sonnet `drawing0412`. Their major incidents remain in raw counts, but empty inventories yield null rates. Five other drawings have no estimated connectors. This makes the valid-rate denominators differ despite the common-ID comparison.

## Repeat and grouping disagreement

- Incident severity-count vectors differ on 222/440 images. Minor counts differ on 206 (mean absolute difference 0.97 incidents); major counts on 77 (0.25).
- Label inventories differ on 125 images; connector inventories on 42. Affected-item count vectors differ on 269. Counts of multi-item incidents differ on 188.
- Nine images have different incident counts despite identical inventory counts and affected-count vectors. This is a grouping proxy, not proof that the same individual items were affected. Pass-local IDs cannot be matched blindly.
- A concrete grouping change: original `drawing0111` groups four tiny encoder labels into two readability incidents in broad1, but four incidents in broad2. Other findings also change. The JSON lists 293 loose spatial split/merge candidates; they are not adjudicated duplicates.

## Validation issues and supplemental heads

- No unknown defect affected IDs, duplicate inventory/finding IDs, exact duplicate findings, or invalid boxes among 104,073 checked boxes. All reports have `clarity_observations`; all focused reports have `open_head_audit`.
- Five focused head-audit entries in three reports use non-inventory connector IDs: `drawing0147` uses `key:L4` / `key:L5`; `drawing0235` uses `K1`; `drawing0237` uses two slash-joined connector groups. These describe legend samples or shared heads, but are not exact connector foreign keys.
- Eleven broad incidents have empty affected lists: seven minor stray-mark incidents and four major missing-render incidents. Keep them in raw incident counts; exclude their unassigned marks from item rates. Do not invent affected items.
- The legacy `defect_calibration.parse` rejects empty affected lists but omits clarity/head-list checks; existing saved reports bypass parsing in `one()`. The current pilot parser explicitly allows empty lists and requires clarity, but does not validate `open_head_audit`. Saved-file checks above therefore matter more than receipt status alone.
- Focused reports contain 56 supplemental findings (51 minor, 5 major; 3 uncertain), 396 audited open heads and 12 heads marked defective. Findings are not limited to those open heads: 26 reports have 45 findings despite empty open-head lists, often describing filled heads. Do not treat all 56 as open-chevron defects.
- 51/56 focused findings overlap at least one broad finding box at IoU >= 0.5. This is only a duplicate-candidate screen. A confirmed repeated description is `drawing0011`: focused D1 and both broad D2 findings describe the same truncated filled head at the peritoneum panel border. No within-focused finding pairs meet that overlap threshold; no exact within-focused duplicates were found. The other five findings are not established new incidents merely because they fail the overlap threshold. **Focused findings and inventories are not pooled into broad counts or denominators.**

## Comparison with summary.json

Independent recomputation agrees with every saved per-report count, per-image mean/rate, and all-available model mean/macro rate (floating-point roundoff only). No numerical discrepancy found. `summary.json` compares available subsets of 44, 46 or 50 images; the new 44-ID comparison intentionally differs. The machine JSON contains both populations, per-drawing results, denominator counts and issue details.

These are unvalidated rendering-defect estimates, not a ranking of overall diagram quality, content fidelity or explanatory power. Originals are comparison images, not quality gold; a high original minor count is not automatically a false alarm.

## Addendum: successful-render comparison (2026-11-29)

The parent confirmed two browser broken-image placeholders and XML-parsed all 390 generated SVG sources. Its saved `render_audit.json` identifies exactly two invalid sources: Opus `drawing0162` (`pmc-PMC13662679-f6`) and Sonnet `drawing0412` (`arxiv-2607.15908-f3`). No sources were repaired and no images or judgments were regenerated.

The existing **44-ID raw-availability comparison is unchanged**. A separate `successful_render_common_rows` comparison excludes both affected figure IDs for every model and original, leaving **42 shared successfully rendered IDs**. It supplies the same incident means, macro/pooled affected-item rates, uncertainty, disagreement and actual denominator counts. Focused findings remain unpooled.

Output validity is separate from these conditional drawing-defect estimates. Across all 50 IDs: Fable has 6 refusals, 0 invalid SVGs and 44 valid renders; Opus has 4 refusals, 1 invalid SVG and 45 valid renders; Sonnet has 0 refusals, 1 invalid SVG and 49 valid renders. The other five generated models have 0 refusals, 0 invalid SVGs and 50 valid renders each. All 50 original published images are available (not SVG outputs). These counts are in `output_validity.models`. A valid source/render is not proof of visual or scientific correctness.

The 42-row comparison estimates defects **conditional on successful rendering**; it must not hide or penalize refusals and invalid SVGs inside those defect rates. Output validity remains an independent all-50 result.
