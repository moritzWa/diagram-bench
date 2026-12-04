# Provisional combined ranking: declared before visual-explanation scores exist

Written 2026-11-30. Moritz asked for a combined ranking after the 50-row visual-explanation run. He deferred weights on 2026-11-25. This file fixes one provisional method **before** any visual-explanation report exists (runs/visual_explain_pilot50_v1 has no reports at the time of writing). It is a reporting choice, not a validated measure of overall quality.

## Three rubric scores, each 0 to 100, higher is better

1. **Content** = facts retained. Existing judge. Yes = 1, partly = 0.5, no = 0, mean over the task's fixed facts. Unchanged.
2. **Visual explanation** = mean of the agreed no / partly / yes checks (1 / 0.5 / 0) on the mechanism-and-communication criteria, averaged over two passes, times 100. Protocol: research/scoring/visual-explanation-protocol-nov29.md. Label and connector *rendering* flaws are counted only in the next score, not here.
3. **Drawing quality** = 100 × (1 − R) per drawing, then the mean over tasks. For each of the two broad defect passes, R = (affected minor items + m × affected major items) / (estimated labels + estimated connectors), capped at 1. Each affected label or connector counts once at its highest severity in that pass. Average R over the two passes. **Primary m = 3** (a major incident counts three minor). Unassigned incidents, such as stray marks, are not in R. A drawing with zero estimated items has no score and is excluded and counted.

The focused arrowhead pass and the clarity observations stay out of all three scores.

## Combined score

**Primary: equal-weight arithmetic mean of the three scores**, 1/3 each. Rank the eight generated models. Published originals are a baseline and are not ranked.

Primary population: the same successfully rendered tasks for every model (42 tasks in the historical matched set). Refusals and invalid SVGs are reported beside the ranking.

## Declared sensitivity checks (all reported, none replace the primary)

- Failure policy variant over all 50 tasks: a refusal or invalid SVG scores 0 on all three dimensions for that task.
- Excluding the flagged PMC13647574 figure 2 (41 tasks).
- Drawing-quality severity multiplier m = 1, 2 and 5.
- Geometric mean instead of arithmetic mean.
- Weight grid: all weights in steps of 0.1 that sum to 1. Report how often each model ranks first and its rank range.
- Rank by a mean of the three per-dimension ranks.
- Bootstrap over tasks (2,000 resamples, seed 20261130): rank frequencies. This is task-sampling spread only. It is not judge accuracy.
- Show the combined score beside API-equivalent generation cost. Cost is not part of the combined score.

## Limits to state wherever the ranking appears

One judge family, including its own model family. Estimated inventories. Some pilot figures were calibration examples. No human-validated accuracy. Facts kept does not verify scientific truth. Equal weights and m = 3 are provisional choices, not findings. If the first place model changes under the declared checks, say so and do not claim a winner.
