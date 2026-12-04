# DiagramBench

An open benchmark for one question: can a model turn the written brief of a scientific figure into a faithful, readable diagram, as an SVG?

Status: **work in progress, preliminary.** Author: [Moritz Wallawitsch](https://www.moritzw.com). Pilot write-up and charts: https://diagram-bench.pages.dev/

## The task

A model gets the written brief of one figure from a recent paper, plus a hint list, and returns one SVG. The SVG is rendered. Three rubrics score it, and they stay separate:

1. **Facts kept.** A fixed fact list per figure. A judge sees only the rendered image, not the paper, and marks each fact yes, partly or no.
2. **Visual explanation.** Eight checks (encoding, connector meaning, labels, hierarchy, layout, quiet secondary marks, epistemic status, mechanism), each no, partly or yes.
3. **Drawing defects.** An image-only judge inventories labels and connectors, then lists defects as minor or major over two passes.

The pilot also reports an equal-weight combined score. Those weights were declared before any result (`docs/combined-ranking-preregistration-nov30.md`).

## What is in this repository

| Path | What |
|---|---|
| `data/tasks/tasks.csv` | The 422 curated source figures: id, title, venue, license, DOI, source URL |
| `data/tasks/prompts/` | The exact model input (brief and hints) for each of 420 executable tasks |
| `data/facts/` | The fact rubric for each task |
| `data/hints/` | Hint lists |
| `data/generations/` | The SVG each of eight models returned, per task |
| `data/judge/` | Per-judgment reports: fact verdicts (`facts/<model>/<task>.json`), drawing-defect reports (`defects/`), visual-explanation reports (`visual/`). `data/pilot50/defect_plan.json` maps `drawingNNNN` to model and task |
| `data/pilot50/` | Scores, audit, cost analysis and the combined ranking for the 50-task pilot |
| `harness/`, `prompts/` | Generation, rendering, judging and scoring code |
| `docs/` | Scoring spec, protocols, paper outline |

Not in this repository: rendered PNGs of the drawings, raw judge prompts, replies and receipts (about 2 GB), the original figure images, and the crawl and screening pipeline the 422 were chosen from. The harness scripts refer to those by path, so you can read the code, rubrics, outputs and every score here, but you cannot rerun the whole pipeline from this repository alone. SVGs can be re-rendered with `harness/render.py`.

## Pilot result (preliminary)

50 tasks, 8 models, 42 tasks where all eight returned a valid drawing. On those 42, the combined score ranked Claude Fable 5.2 first (85.4), then GPT-6.2 Sol (82.6) and GPT-6.2 Astra (82.4). Facts kept ranged from 75.1% to 83.6%. Drawing incidents ranged from 2.4 to 17.8 per image.

Read these as preliminary:
- The judges are one model family (GPT-6.x), and four of the eight compared models (Luna, Sol 6.1, Sol 6.2, Astra) are in that family. The judge also scores drawings by its own model.
- Label and connector inventories are the judge's estimates.
- No score has been validated against independent human labels. I reviewed samples by eye.
- Fable 5.2 refused 6 of 50 tasks and Opus 5.5 refused 4. Rankings use the tasks all models drew, so output validity is reported apart from quality.
- Published figures are a baseline, not a gold standard.
- Fact retention does not check scientific correctness or claims the drawing adds.
- The combined score is one preregistered choice of weights. The three rubric scores are the primary result.

## Licenses

- **Code** (`harness/`, `prompts/`): Apache License 2.0 (`LICENSE`).
- **Data I wrote or generated** (rubrics, hint lists, briefs, scores, model outputs, analysis): CC BY 4.0. The nine tasks whose source papers are CC BY-SA 4.0 give derived data under CC BY-SA 4.0 (see `data/LICENSE.md`).
- **Source figures** are not copied here. Each task links to its paper (DOI and URL in `tasks.csv`) and keeps that paper's license. The 422 papers are openly licensed: 410 CC BY 4.0, 9 CC BY-SA 4.0 (those figures stay CC BY-SA), 2 CC0, 1 US government public domain. Briefs quote or paraphrase the papers.
- Task `pmc-PMC13647574-f2` has author-disclosed AI-generated artwork. Treat it as excluded or label it.
- Not every figure was checked for third-party images embedded inside it.

## Caveats about the data

- No private holdout exists yet. Everything here is public, so models can be trained on it. Later comparisons should use a fresh, private set of tasks.
- The cohort is 422 screened figures, not individually human-approved.
- Model outputs came through subscription command-line tools; costs in `data/pilot50/` are API-equivalent estimates, not invoices.

## Contact

Issues and pull requests are welcome.
