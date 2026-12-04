# Visual-explanation protocol for the 50-row pilot

Written 2026-11-29 (updated 2026-11-30 for the scores.json interface). **No model call has been made.** The shared ChatGPT subscription is at 100% weekly usage (reset about 2026-12-02 19:04 ET) and the quota guard blocks at 85%. Everything is prepared so the run can start unattended after the reset.

This applies the **already agreed** rubric (see agreed-rubric-status-nov29.md). It adds no new axes, no 0-4 scales, no anti-box rule and no weights. Ratings are no / partly / yes = 0 / 0.5 / 1. There is no N/A rating (Moritz removed it on 2026-11-19, internal review). Combining with content and drawing quality is a separate, preregistered step (combined-ranking-preregistration-nov30.md) and is not done here.

## 1. Mapping: which of the 8 original checks are scored here

The eight checks come from harness/criteria_v3_probe.py and criteria_v3_compare.py: encoding, connectors, labels, hierarchy, layout, quiet, status, mechanism. Faithfulness (the ninth, "Faithfulness to supported content") is not in the eight: it is the fact-retention score. The drawing-defect judge (runs/defect_pilot50_v1) already counts label legibility, collisions, clipping, clearance and padding, connector rendering flaws and arrow construction. To avoid double counting, every check below is scoped to **what the drawing communicates**, never to how it is rendered.

| Check | Kept here? | Scope in this judge | Evidence for the decision |
| --- | --- | --- | --- |
| encoding | yes, unchanged in meaning | Do differences in color, shape, size, line style or position match distinctions the subject involves, and does the same thing look the same? Variation implying false groupings is a gap. Palette size and decoration earn nothing. | criteria_table.html row 2 and RUBRIC_SYNTHESIS.md card 2 (Christiansen pdf 135-136, Tufte pdf 108). Decision on 2026-11-19: color is judged by whether it carries meaning. |
| connectors | yes, **semantics only** | What each kind of line or arrow means (direction, causation, inhibition, containment), supplied by context, label or legend. Different relationships must not share one unmarked connector. How the line is drawn (arrowhead construction, routing, crossings, touching text) is excluded. | criteria_table.html row 3 (Craig pdf 40, 57-110). The defect judge owns "connector rendering" and "arrow construction". |
| labels | yes, **narrowed to naming strategy** | Is each element named directly (beside it or by a short leader) without a lookup code, distant key or unexpanded abbreviation? Legibility, contrast, clipping, collisions and padding are excluded. | criteria_table.html row 4 assigns contrast, overlap, clipping and label distance to the program/defect checks and says "Model only for 'no lookup'". Only that remainder stays. |
| hierarchy | yes | Entry point and main message; primary content more prominent than supporting content. | criteria_table.html row 5; no defect-judge overlap (the table calls it new). |
| layout | yes, **communication structure only** | Grouping, one flow direction or a ring for cycles, comparable panels sharing structure and scale. Spacing, alignment slips and overlaps are excluded. | criteria_table.html row 6 ("Mostly measured, not asked"): the measured part is rendering and belongs to the defect judge, the grouping and flow part is communication. |
| quiet | yes | Frames, backgrounds, legends and decoration stay quieter than the primary content. Required complexity is not clutter. A sparse drawing is not quiet merely because it is sparse. | criteria_table.html row 7; synthesis card 7 ("Complexity the source requires is not extraneous"). Kept because the requirement names it; expect saturation. |
| status | yes | Established, proposed, uncertain or context-dependent distinctions that the subject facts mark stay visible (dashed, faded, symbol, wording). | criteria_table.html row 8; Christiansen pdf 188, 209-215. |
| mechanism | yes | Spatial or physical setting that the subject facts describe is carried by placement, containment, drawn structure or depicted change, not only a text label naming it. | criteria_table.html row 9; Moritz 2026-11-19 "criterion explaining the biological illustration versus boxes gap" (seq 12300). |

Net: all eight are scored, but labels, connectors and layout are rewritten so they cannot count a rendering flaw. The prompt tells the judge not to lower any rating for text collisions, clipping, contrast, tiny type, overlaps, arrowhead construction, routing, padding or alignment, and to put anything of that kind only in unscored clarity observations if it makes meaning undeterminable. The preregistration (combined-ranking-preregistration-nov30.md) says the same: label and connector rendering flaws are counted only in the drawing-quality score.

### Applicability without an N/A rating

Every check always gets no, partly or yes. For **status** and **mechanism** the judge also records a descriptive boolean "relevant", decided from the SUBJECT FACTS only, never from the image. It does not change the rating. The score for a pass is the mean over the six core checks plus status and mechanism when they are relevant. A figure counts a conditional check as relevant when at least half of all saved reports for that figure (all candidates, both passes) mark it relevant, so a sparse redraw cannot exempt itself from mechanism by looking abstract. A per-pass all-eight mean is also saved as a sensitivity column in the runner's internal summary, not in scores.json.

Why this and not "yes if it does not pretend to be physical": that wording gave a four-circle redraw a free yes on mechanism (runs/criteria_v3_compare, seq 12884 analysis). Excluding irrelevant checks from the mean removes the free pass without reintroducing an N/A output.

## 2. Design

* Judge: openai/gpt-6.2-astra, effort high, through subscription_test/run_opencode_model.py with --fail-fast, bounded 1000 s per call, no paid API fallback.
* Input: one image plus the numbered SUBJECT FACTS for that row (runs/bench_facts/facts_all.json, fact text only). The facts define the subject; they are not counted. No model identity, no source SVG, no reference image, no defect report. Images are copied to hash-named PNG files, and the judge sees only that path.
* Population: the 438 successfully rendered images in runs/defect_pilot50_v1/plan.json (440 inputs minus the two invalid SVGs in render_audit.json: drawing0162 and drawing0412). It includes the 50 published originals as the baseline. The 10 refusals have no image. Drawing ids are the ones in the defect plan.
* Two independent passes per image: 876 full calls. Calibration adds 32 calls per prompt version (one revision allowed, so at most 64).
* Output per check: rating, a localized visible observation, a gap statement unless yes, an uncertain flag. Up to five unscored clarity observations are kept separately.
* Pass score = mean over applicable checks of 1 / 0.5 / 0. Drawing score = mean of its two pass scores. Both pass scores are kept.
* The runner writes runs/visual_explain_pilot50_v1/scores.json with exactly protocol_sha256, gate {status, details} and drawings. Each drawing has candidate, figure_id, pass_scores, mean_score, criteria_means, uncertain_checks (count of uncertain check ratings over both passes). A drawing missing either pass is absent, never 0. Drawings are written only after the gate has passed. No combined score is computed anywhere here.
* Frozen prompt: harness/visual_explain_pilot50.py constant SYSTEM_V1, saved as runs/visual_explain_pilot50_v1/prompts/v1.system.txt, SHA256 79e1c4530e250790008aa16097e7caaf27850dc4eeb0b526316f4ada136819e3. The prompt and a mid-run change are guarded by hash checks.
* The prompt's main anti-failure clause: a clean, sparse drawing that leaves out distinctions, relations, locations or statuses the subject facts involve has not carried them, so it cannot rate yes on the check that concerns them. This is the specific failure Moritz flagged on 2026-11-19 (a tidy redraw scoring above an original that explains "like 10 times better").

## 3. Calibration gate (declared before any score exists)

Manifest: runs/visual_explain_pilot50_v1/calibration_manifest.json. Eight pairs, sixteen images (limit 24), two passes each. Expected ordering comes from **owner statements only**. **This is not independent validation**: the owner comparisons were seen while the earlier rubric versions were being shaped, and none of these figures is among the 50 pilot rows.

| Pair | Tier | Expected | Owner statement |
| --- | --- | --- | --- |
| laptm4b (pmc-PMC13662648-f4) | strict | published > caption redraw | 2026-11-19 screenshot: "the left one is obv better but it scored the re-draw higher" |
| ssd (pmc-PMC13670170-f6) | strict | published > caption redraw | same message: "like 10 times better at explaining the thing" |
| baff (pmc-PMC13752573-f1) | strict | published > redraw | human anchor, subscription_10/visual_calibration_v2/README.md |
| atlas (arxiv-2609.03843-f3) | strict | published > redraw | human anchor, same file |
| h3k18 (pmc-PMC13744791-f3) | supporting | published > redraw | skim agreement that the redraw fails depiction (moritz_adjudication.json, provisional) |
| erphagy (pmc-PMC13752564-f3) | supporting | published > redraw | same skim adjudication |
| iqp (arxiv-2611.05483-f1), wheat (pmc-PMC13690664-f7) | diagnostic | none | no owner ordering; both published figures are boxes and arrows. Reported only, never gating. They show whether box diagrams are punished. |

Gate rules (also stored in the manifest):

1. A pair is reproduced when the owner-better image's mean score exceeds the other's by at least the tier margin: strict 0.10, supporting 0.05. Strict pairs also need the owner-better image ahead in both passes separately.
2. The gate passes when all four strict pairs are reproduced, at least one supporting pair is reproduced, and the mean margin over the six strict and supporting pairs is at least 0.15.
3. If it fails, **one** documented prompt revision is allowed: run revise with a new prompt file and a written reason. The runner stores v2, the unified diff against v1, the reason and the v1 gate result, then re-runs calibration (32 new calls). The calibration pairs are not changed.
4. If v2 also fails, the runner stops for good (state gate_failed_final) and the result is reported as is. No third prompt, no threshold change.
5. On a pass the prompt version is frozen (frozen.json with its hash) and the full run starts.

The calibration images come from earlier ten-row runs and caption-only redraws, so they are a different distribution from the pilot's brief-based redraws. Passing the gate does not make the pilot scores validated.

## 4. Runner behavior

harness/visual_explain_pilot50.py. State in state.json. Phases: prepared, calibrating, frozen, full_running, complete; stopped_failure and blocked_quota mean stopped with state saved; gate_failed_needs_revision and gate_failed_final stop at the gate.

* Canary: the first calibration job runs alone. Only if it parses and passes the model-identity check do the other calls start (2 in parallel).
* Quota: before every call, defect_calibration.quota refuses when the ChatGPT window is at 85% or more or cannot be read. That stops the run cleanly. A quota block spends nothing and consumes no attempt.
* Failure policy: the first failed call (transport error, timeout, wrong answering model, invalid JSON) stops the run. There are no automatic retries and no timeout increases. A failed attempt is moved to attempts/attempt_NNN/ with its receipt, reply and stderr. A manual rerun tries that job once more; after three attempts it needs a human.
* Resume: jobs with report.json are skipped. A saved reply that parsed after a crash is re-parsed without a new call.
* Receipts record the prompt version, system and prompt hashes, usage and answering model, paid API charge 0.
* Exit codes of run: 0 complete, 3 stopped (quota or failure), 4 gate failed.

## 5. Launch after the reset

1. Confirm the ChatGPT quota is below 85% (the runner also checks).
2. From harness run, as a native background shell with a long timeout (for example 12 hours; a shorter limit would only cut a resumable run): python3 visual_explain_pilot50.py run
3. Exit 3 means quota or a failed call: read run_failures.json and state.json, fix the cause, rerun. Exit 4 means the gate failed: read calibration/v1/gate.json (per-pair scores and per-check means), write the one revision if justified, run revise, then run again.
4. python3 visual_explain_pilot50.py summarize rewrites summary.json and scores.json from saved reports at any time. It makes no call.

## 6. Known risks and limits

* The judge and the drawings share a model family (Astra and Sol judge Astra, Sol and Luna drawings). The preregistration lists this limit too.
* The anti-sparse clause makes the score partly correlated with fact retention: a drawing that omits what the facts involve cannot rate yes on the matching check. Content and visual explanation are not independent columns. Report them side by side, not as additive evidence.
* Hierarchy, quiet and layout may saturate near yes for most images, as in the v3 probe. Saturated checks add little; per-check distributions are in summary.json.
* The relevant flag is a model judgment from the facts. Figure-level majority voting reduces but does not remove noise.
* The gate thresholds (0.10, 0.05, 0.15) are declared choices, not derived. Supporting pairs rest on skim-level adjudication. Four strict pairs and two supporting pairs can only detect gross inversions.
* The calibration redraws are older gpt-6.1-sol drawings: two caption-only (laptm4b, ssd) and six brief-based (from the ten-row pilot); the pilot redraws use full briefs and eight different models. Calibration originals are re-encoded to PNG like the pilot images but their native sizes differ.
* A 940-call upper bound (876 + 64) at high effort may not fit one weekly allowance. The run is resumable and stops at 85%.
* One judge, two passes, estimated by the judge itself: not human-validated accuracy.
