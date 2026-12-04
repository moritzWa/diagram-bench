# diagram-bench: paper outline and remaining work

Status: 29 November 2026. Personal research project by Moritz. The reviewed
50-figure drawing-defect pilot works well enough to proceed, with minor
imperfections. It is not the full visual evaluation or a validated human judge.

**Current scope decision:** write up the fixed 50-row study first. Extending
visual judging to the remaining source pool is a later study, not a gate for
this paper. Keep the historical 50-row sample and matched42 analysis explicit,
including the flagged-source sensitivity. No full-cohort run is authorized.

**Cost analysis:** add generation token usage and a three-way comparison of
content retention, drawing defects and generation cost. Prefer saved exact
usage receipts over token estimates from SVG text. API-equivalent costs use
dated, verified prices and explicit cache/reasoning rules; they are not the
cash cost of subscription CLI access. Report judge costs separately.

Cost audit is now complete for all 400 final model-by-task attempts. One extra
archived Opus timeout has unknown usage. The chart uses the same42 final
successful outputs for each model and official Standard API rates checked
29 November 2026. Its no-cache counterfactual reprices total prompt tokens at
the normal input rate and visible plus reasoning tokens at the output rate.
Context tiers are selected per request. This is not an actual subscription
invoice, and cache-enabled invoices could be higher or lower. Saved calculations
are in generation_cost_analysis.json/.md; no new inference was used.

## Paper outline

### 1. Introduction: scientific diagrams need more than correct words
- Study whether models turn a complete scientific brief into a useful diagram.
  Separate content retention, drawing defects, and visual explanatory power.
- Contribution: a curated scientific-diagram task set, fixed shared inputs, saved
  SVG outputs, and inspectable evaluations. No overall winner is established.
- Treat diagrams plus spoken explanation as a motivating hypothesis, not proof
  of a universal visual-processing advantage. No user study has been conducted.

### 2. Related work and basis for evaluation
- Compare scientific-figure generation/evaluation work, including SciFig-Eval
  and FigureCode, using the existing local research and checking citations before
  submission. Do not claim priority without a final literature check.
- Separate task-specific human evidence about graph reading (Purchase, Ware,
  Huang) from expert design guidance (Christiansen, Tufte, Lockwood, Craig,
  Robertson). Neither directly validates this automated judge.
- Define explanatory power as graphics carrying relevant meaning. Icon counts,
  decoration, and visual complexity are not substitutes. Boxes and arrows can
  be the right representation.

### 3. Task set and fixed generation protocol
- Explain source screening: 422 curated figures, 420 executable paper briefs.
  Report domains, selection rules, exclusions, source provenance, and licenses.
- Eight models completed generation attempts on the same 420 tasks. Each got
  the fixed shared brief and hints and was asked for one SVG. Preserve refusals
  and invalid outputs rather than repairing or replacing them after inspection.
- Disclose the author AI-assisted-artwork statement for PMC13647574 figure 2.
  The row is quarantined from future source selection. Preserve the historical
  pilot and show an explicit exclusion sensitivity analysis.

### 4. Evaluation: three distinct questions
- **Content:** estimate which source-derived facts survive in the output,
  including facts conveyed beyond text. Existing reports cover the full task
  set's available outputs; this is not measured reader comprehension.
  Facts written in text boxes can earn credit. This score does not independently
  verify scientific truth or penalize every unsupported extra claim.
- **Drawing defects:** whole-image GPT-6.2 Astra, high reasoning, two broad
  estimates plus one focused open-head pass. Define labels, connectors,
  incidents, affected items, severity, and count uncertainty. Average the two
  broad passes. Keep minor and major results separate.
- Report both incidents per image and normalized affected-label/connector
  rates. Inventories are estimates. Count an item at its highest severity per
  pass; zero inventory gives a null rate, not zero. Distinguish macro image
  averages from pooled rates.
- Keep focused findings supplemental: 51 of 56 overlap broad finding regions
  at IoU ≥ 0.5. Region overlap suggests duplication, not confirmed identity.
  Do not pool focused findings or inventories into broad totals.
- **Visual explanation:** the criteria were agreed on Nov 19 and reaffirmed
  on Nov 25. The missing work is completing their application to these 50
  rows, not designing another rubric. Recover the accepted no / partly / yes
  checklist for encoding, connector meaning, labels, hierarchy, layout,
  quietness, epistemic status and physical mechanism. Do not revive historical
  richness penalties or unapproved composite formulas.

### 5. Results: content coverage and the reviewed visual pilot
- Content: 420 saved fact sets; 3,292 generated-output reports and 420 original
  reports. Five models have 420 reports, Fable 381, Opus 392, Sonnet 419. The
  eight-model report intersection contains 381 rows. Audit missing-report
  reasons and render validity before treating this as a final matched result.
- Visual pilot: 1,320 saved reports on 440 PNG inputs (390 generated, 50
  originals). Two PNGs depict invalid source SVGs, leaving 438 actual renders.
  Keep all-50 validity accounting beside the conditional comparison: 10
  refusals (Fable 6, Opus 4), two invalid SVGs (Opus 1, Sonnet 1).
- Explain the 44-row common-availability subset and 42-row common-valid-render
  subset. Use the latter for matched drawing comparisons, not as a way to hide
  failures. Originals are comparison images, not flawless gold.
- Show content, minor/major incidents, affected-item rates, and output validity
  side by side. Haiku has the lowest unweighted incident total on matched42;
  Fable has fewer major incidents but six refusals. Neither is an overall
  winner. Prefer separate axes and a Pareto view over an invented composite.

### 6. Exploratory BioRender case, outside the SVG leaderboard
- One completed first draft, not a multi-case comparison. State the workflow,
  raster-export constraint, timing, credits, and unscored status. Use the
  paragraph below. Do not infer backend architecture from the output.
- Show the saved draft beside the frozen brief and existing model outputs.
  Separate descriptive scientific omissions from formal drawing-defect scores.

### 7. Limitations, release, and conclusion
- One model judge, including its own family; selected calibration cases;
  uncertain inventories; residual false positives and misses; no calibrated
  accuracy confidence intervals. Repeated estimates measure repeatability,
  not accuracy. Do not imply a blinded human validation study.
- Discuss selection bias, refusals, invalid SVGs, source copyright, and
  AI-assisted source-artwork curation. Fewer defects can accompany less content.
- Keep the holdout private by default. Paper/code release is intended, subject
  to rights checks. Source images and vendor outputs need separate decisions.

## BioRender paragraph usable now

We also tested BioRender's official MCP workflow on one public-source task,
PMC13671469 figure 6, using the same complete brief and hints. One earlier task
exceeded the workflow's 1,000-word limit before any preview; we selected this
shorter task before seeing an output. The first draft took 28.7 seconds and used
five free credits. We made no edits. BioRender Basic returned raster images,
and its editor showed one object, so we exclude this case from the SVG
leaderboard. The draft contains recognizable biological pictograms, but our
inspection found missing or unclear recruitment connections and feedback
qualifications. These are descriptive observations, not formal scores. Formal
judging stopped before any call because subscription usage reached 89%, above
the 85% guard. Moritz reports explicit benchmarking permission from founder
Shiz Aoki; this does not establish unrestricted publication rights under Basic.

### Future wording only, not current results
- **After this case is scored:** “On this single case, BioRender received
  [minor/major estimates] under the frozen drawing-defect protocol. Content
  retention was [separate result, if evaluated]. Export and workflow differences
  limit direct comparison.” Fill only from saved reports.
- **After cases are expanded:** “We evaluated [N] prospectively selected biology
  tasks using [fixed selection and failure rules]. [Results and denominators].”
  Do not use this wording until those cases exist; retain every attempted case.

## Remaining work, in order

### Required for the 50-row paper v1
1. **Freeze the pilot analysis manifest and failure rules.** Explain the
   422/420 source-pool counts, but use the existing 50-row study for the main
   results. Preserve refusals and invalid renders as outcomes. Name matched42
   and the AI-assisted-source exclusion sensitivity explicitly.
2. **Freeze the reviewed defect protocol.** Preserve prompts, hashes, model
   settings, parser checks, uncertainty fields, and supplemental-pass rules.
   Audit known parser/connector-ID issues without silently changing saved
   results. Existing user review supports proceeding, not a claim of measured
   detector accuracy.
3. **Cost accounting and joint plots: complete.** Keep the saved generation
   token audit, price snapshots and no-cache counterfactual calculation.
   The chart shows content retention, defects and generation cost together.
   Preserve the missing Opus-timeout charge as unknown and keep judging costs
   separate. No combined quality-price score has been selected.
4. **DONE 2026-12-03: visual-explanation rubric applied to the 50 rows.**
   Prompt v1 failed calibration (strict pairs 3/4, mean margin 0.146 vs 0.15).
   The one allowed revision (v2, extends the anti-sparse rule to hierarchy,
   layout and quiet) passed: strict 4/4, supporting 1/2, mean margin 0.250.
   The revision was informed by the failed run, so the pass is not independent
   validation. Full run: 876 of 876 calls, 438 drawings scored, no prompt or
   threshold change after the gate. Some calls hit missing or malformed JSON
   or a provider overload; each was rerun as a fresh call (failed attempts are
   kept) by harness/visual_explain_supervisor.py. Combined three-rubric
   ranking: Fable 85.4, Sol 6.2 82.6, Astra 82.4, Sol 6.1 80.6, Opus 78.1,
   Haiku 77.2, Sonnet 68.4, Luna 64.9 (matched 42). Fable leads in 7 of 8
   declared views; Sol 6.2 leads when failures score 0 on all 50. Original
   text kept below for history. Recover and
   version the accepted no / partly / yes checklist. Check its known sparse,
   tidy-redraw failure against saved owner-callout pairs and rich controls;
   these are calibration examples, not an independent validation claim.
   Then apply the unfinished qualitative checks to the existing 50 rows only.
   Preserve facts and defect results, report qualitative criteria separately,
   and do not ask the owner to redesign or relabel the benchmark. The criteria
   were approved; weights and the new execution freeze are still outstanding.
5. **Produce final analyses and paper artifacts.** Match content and visual
   populations, separate severities and validity, report denominator/repeat
   uncertainty, and run the AI-assisted-source sensitivity. Keep composite
   scoring out of v1 unless weights and failure handling are declared before
   full results. Any sampling intervals must not be called judge-accuracy
   intervals. Select traceable examples, check citations, and write the paper.
6. **Check release rights and package reproducibility.** Publish permitted code,
   prompts, manifests, and results; retain the private holdout. Resolve image
   redistribution rights before embedding source or BioRender artwork in a
   public paper. Benchmark permission is already user-attested; no new founder
   permission request is needed.

### Optional extensions, not gates for v1
- Extend defect judging to the remaining source pool only after the 50-row
  write-up and explicit authorization. Reuse eligible pilot reports. The
  nominal ceiling for 420 tasks × (8 models + originals) × three checks is
  11,340 checks before refusals, invalid outputs, quarantine policy and cache
  reuse. Build the actual manifest before estimating remaining calls or cost.
- Score the saved BioRender case after the scheduled 2 December quota reset.
  Only that follow-up is scheduled; it does not authorize a full-cohort run.
  Keep the case descriptive if judging remains unavailable. More BioRender
  cases require prospective selection and consistent failure handling.
- Add independent judges or a real reader-comprehension study. These would
  strengthen validity, but no such results exist now.
- Add models or rows, grants, Qwen post-training, and tool-specific studies.
  None is required to finish the current eight-model benchmark.

## Local evidence
- `runs/bench_facts/`, `runs/bench_judge/comparison_summary.json`, and saved
  `report.json` files: current content coverage.
- `runs/defect_pilot50_v1/AUDIT.md` and `LEADERBOARD.md`: pilot accounting,
  matched42 results, uncertainty, and validity.
- `research/diagram-best-practices.md` and `research/books/RUBRIC_SYNTHESIS.md`:
  literature and limits of proposed criteria. Older scoring specs include
  historical policies, not the final paper protocol.
- `research/curation/PMC13647574-f2-provenance.md`: source-artwork disclosure.
- `research/tools/biorender-one-result.md` and `viewer/biorender_one.html`:
  single-case workflow, outputs, observations, and quota blocker.
