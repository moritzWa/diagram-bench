# Completed 50-figure defect pilot

All 1,320 planned reports are saved: two broad passes and one focused check for each of 440 submitted images. Eight generated models and published originals; ten provider refusals were not scored as zero. No full-cohort run, new drawings, repair pass, paid API, training, publication or grant submission was performed.

The independent audit verified every receipt, answer-model identity, frozen prompt hash, input/source hash and recomputed aggregate. Raw counts and normalized estimated affected-item rates agree with summary.json. Failures, partial sessions and recovery attempts remain preserved separately; 1,320 is the number of valid planned reports, not a claim that no extra failed attempts occurred.

## Interpretation

- These are unvalidated model estimates of rendering defects, not overall diagram-quality scores. Content retention remains separate. Clarity observations remain separate and non-scored. No final weighting or combined score is selected.
- Both broad estimates are retained. Label inventories differ on 125/440 images and connector inventories on 42/440. Averaging estimates does not remove systematic grouping uncertainty.
- Of 5,659 broad incidents across both passes, 523 (9.2%) are explicitly uncertain. The 738 clarity observations are not defect incidents.
- The focused reports add 56 proposed findings, but 51 overlap at least one broad finding box. Spatial overlap is only a duplicate-candidate screen. Focused findings are not added to the broad counts or denominator estimates.
- Five focused-head inventory entries use nonstandard connector references (legend keys or shared-head groups). Those entries are flagged in AUDIT.md, never used as reliable connector foreign keys or pooled into item rates.
- Eleven broad incidents have no affected inventory item: seven stray marks and four missing-render observations across the two passes. They remain in raw report counts and are excluded from affected-label/connector rates.

## Output validity

Source XML validation confirmed exactly two invalid SVGs among the 390 generated images: Opus drawing0162 and Sonnet drawing0412. Their saved PNGs are browser broken-image placeholders. No repair or substitution was made. The viewer explicitly labels them; their raw judge reports are preserved for audit, not interpreted as ordinary diagram-defect measurements.

The raw common-availability comparison has 44 figure IDs. Conditional successful-render comparisons must use the distinct 42-ID cohort and report refusals/invalid outputs separately. A published original is a baseline, not perfect-quality gold. Do not describe any of these tables as a ranking of overall diagram quality.

## Deliverables

- viewer/defect_pilot50.html: all 50 figure IDs, model selector, refusal labels and invalid-output warnings. All drawing findings are outlined at 50% opacity by default, with click-to-critique and hide/show. Focused checks are separately labeled and excluded from broad counts.
- summary.json: all-available raw per-model/per-drawing estimates, count uncertainty and item rates.
- common_row_summary.json and AUDIT.md: independently recomputed same-row analysis, output-validity distinctions and data-quality details.
- render_audit.json: XML validation evidence for both invalid outputs.

The pilot is complete. Human review of its estimates and the choice of final score weights/full-cohort scope remain separate next steps. No further judge run starts automatically.
