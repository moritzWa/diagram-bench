# harness

## Current scoring change

WiSI's small trajectory/wall/radio scene receives token-illustration credit,
not a higher automatic pass. Its selected-evaluator score is 13.61. What a
picture explains matters more than how much canvas it occupies.
Prior richness assessments are archived under `quality_v1/assessment_history/`.

New generation runs default to `--prompt-version v2`, adding exactly one generic
visual-explanation sentence. Historical library callers and the frozen ten-row
subscription pilot remain explicitly v1. `generation_protocol.json` prevents
mixing task versions in one run directory. The subscription prompt builder also
records the version/hash. This does not authorize any new drawing run.

Final grades now apply `visual-richness-v1`: content/flaw score multiplied by the
lower of absolute visual richness and reference-retention factors. A text/box
summary keeps at most 10%, token illustration 20%, partial depiction 40%.
`score.py` requires `sN.judge_visual_richness.json`, verifies its image hashes and
does not fall back to a high fidelity score if the assessment is missing.

The existing ten were rescored without new drawings or model calls:

```sh
python3 harness/rescore_richness.py
python3 harness/score.py --root runs/subscription_10/candidates --index runs/subscription_10/index.json
```

These richness inputs are explicit retrospective assessments by the current
assistant, not an independently validated judge. Original raw scores remain
unchanged; new quality files and assessments are in `runs/subscription_10/quality_v1/`.

Track A pipeline: generate, render, judge, score, export. Run every command from the repository root. All scripts use only the Python standard library, except `render.py` (Playwright through `uv`). `judge.py` also needs `sips` (macOS) to scale the published figures.

## Commands, in order

```bash
export OPENROUTER_API_KEY=...

# 1. Candidates: one SVG per (row, model, sample) -> runs/A/<row>/<model>/sN.json|.svg
python3 harness/generate.py

# 2. Render: sN.png, sN.metrics.json, sN.crop_K.png for every SVG that has no metrics yet
python3 ~/.claude/scripts/heavy-job.py --wait -- uv run --quiet --with playwright python harness/render.py

# 3. Judge: flaw judge and question judge, 3 judge models each -> sN.judge_<role>_<judge>.json
#    Also creates the published figure as candidate `original` (runs/A/<row>/original/s1.png).
python3 harness/judge.py --workers 12

# 4. Score: consensus over the judges -> sN.score.json
python3 harness/score.py

# 5. Export for the viewer -> viewer/results.js, viewer/results.json; then open viewer/index.html
python3 harness/export_results.py
```

Checks: `python3 harness/score.py --self-test` (every scoring rule on hand-made judge JSON, and the constants against docs/scoring_spec.md). `python3 harness/judge.py --dry-run` prints how many judge calls are left.

Useful filters: `--rows a,b` and `--models a,b` on generate, judge and score; `judge.py --candidates row/model/sN,...`, `--limit N`, `--roles flaws,questions`, `--judges id,id`.

## Resumability

Every step skips work that is already on disk, so each command can be re-run at any time, also while an earlier step is still producing files.

- `generate.py` skips a sample whose `sN.json` exists.
- `render.py` skips an SVG whose `sN.metrics.json` exists (`--force` to redo).
- `judge.py` skips a call whose judge file exists. A file with status `api_error` is retried on the next run; `invalid`, `invalid_json` and `content_filter` are retried only with `--retry-failed`. Format failures get no judge calls.
- `score.py` and `export_results.py` are cheap and always recompute everything. A candidate with no valid judge report yet gets no score file and is absent from the viewer.

To redo one step for one sample, delete its files for that step (for example `sN.judge_*` and `sN.score.json`).

## Cost drivers

- Judge calls: candidates x 2 roles x 3 judge models. With 3 rows, 7 models and 3 samples that is 63 + 3 originals = 66 candidates and 396 calls.
- The flaw judge dominates. Each call carries the judge prompt, the BRIEF and the rubric (about 35k to 40k input tokens) plus the render and up to 40 crops, and returns one entry per rubric item. Measured on the published figures: about 0.11 USD (gpt-6.1-sol), 0.23 to 0.35 USD (opus-5.5) and 0.27 to 0.43 USD (gemini-4-carbon, mostly reasoning tokens, 5 to 8 minutes per call).
- The question judge is small: 0.03 to 0.13 USD per call.
- A report that fails validation is re-asked with the error list (at most 2 extra calls), and the re-ask repeats the whole input.
- Generation: one call per sample with high reasoning effort and up to 48k output tokens.
- Rendering and scoring cost nothing.

## Not implemented yet

- The question judge's no-image baseline (prompts/judge_questions.md, "Question filter"). Every rubric question is asked.
- Track B, the perturbation and position-swap protocols, bootstrap intervals.
