# Authorized 50-figure defect pilot

User authorization: “ok let's do the 50 fig pilot now”. This lifts the previous pilot hold only. It does not authorize full-cohort evaluation, paid APIs, new generations, training, submissions or publication.

Frozen sample: the existing 50 IDs and seed from viewer/inspection50.sample.json. All eight generated models plus the published original baseline. Available: 440 images; ten provider-refused outputs skipped, not scored zero. Three calls per available image: 1,320 subscription calls at concurrency two.

## Fixed evaluation procedure

- GPT-6.2 Astra, high effort, whole image only, anonymous copied image paths. No model identity, source SVG, reference, facts or annotated screenshots supplied to the judge.
- Two independent broad calls use the exact latest connector-recheck prompt, including excessive gaps, source attachment, visibility and open-head joins. Retain both inventories and findings.
- One focused open-chevron inventory uses the frozen dedicated arrowhead-audit prompt. Retain this as a separate supplemental check, not an independently complete defect pass. Its findings are not silently summed with broad counts or pooled into denominator estimates.
- Report raw minor/major incident counts, uncertainties, estimated label/connector totals, and within-pass deduplicated affected labels/connectors at highest severity. Average the two broad estimates provisionally. Affected rates are the average affected-item count divided by the average estimated denominator, never ground truth.
- Clarity observations remain separate and non-scored. No final penalty weights, combined quality score or automatic ranking claim.
- All prompts, source/image hashes, inputs, plans, quota snapshots and call receipts are preserved. Historical runs are untouched.

## Limits and recovery

Subscription only; no paid fallback. Existing quota guard refuses work when usage is unavailable or reaches 85%. Starting shared weekly usage was 56%, so completion within the current quota window is not assured. These percentages are shared-account measures, not causal per-pilot costs.

The initial run stopped on quota/identity failures or six other failed calls. After the Nov 29 failure review, execution was changed to stop on the first failed call, disable benchmark-session retries/recovery through an isolated opt-in plugin, stream partial output to durable event logs, and archive sessions before cleanup even on timeout. No global provider settings changed. A single unfinished-call canary passed with the correct judge and confirmed archive/delete cleanup before the remaining calls resumed. Valid reports were not rerun. Failed attempts were preserved. The call timeout returned to 1,000 seconds rather than relying on a larger timeout. A 24-hour outer execution bound prevents indefinite owned processes.

The fixed sample includes earlier reviewed calibration drawings. This is a pilot of the cohort, not a claim that all 50 rows are independent held-out validation. Published originals are a comparison baseline, not perfect-quality ground truth. Different model refusals mean complete-case coverage differs; report denominators and common-row comparisons rather than interpreting differing subsets as a fair ranking.

Review output will be viewer/defect_pilot50.html, showing all findings at 50% opacity by default, clickable critique selection, hide/show, and separate focused checks. Model-level output is summary.json. The older inspection50 and evaluator runs are preserved.
