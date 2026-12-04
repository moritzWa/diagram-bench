# Strict visual richness v1

Evaluation only. Do not modify the generator prompt. The judge sees the published
reference and candidate image, plus the source-grounded figure scope. It must
assess actual informative visual depiction, not simply correctness or neatness.

## Absolute coverage level

- **0: text-and-box summary.** The explanation is almost entirely prose/labels in
  rectangles joined by arrows. Correct topology and neat colors do not lift it.
- **1: token illustration.** An isolated illustrative form or topic-identifying
  pictograms do little to explain the central mechanism amid a predominantly
  verbal diagram. One nucleosome or ligand icon does not by itself explain local
  recruitment or receptor engagement. Small area alone is not the criterion.
- **2: partial visual explanation.** One or more meaningful graphical operations or
  structures are present, but much of the explanatory content remains schematic
  labels/boxes/equations rather than rich visual representation.
- **3: substantial visual explanation.** Most central concepts are graphically
  expressed through informative forms, context, transformations and encoding.
  Prose supports the picture rather than substituting for it.
- **4: rich visual explanation.** The picture consistently does the explanatory
  work across the central mechanism, with appropriate domain-specific visual
  forms, relationships, context and hierarchy.

This benchmark deliberately scores a correct but visually impoverished block
diagram low. Abstract boxes/operators can be scientifically appropriate without
being visually rich. Exact molecular artwork, photorealism, mandatory icon count
and six colors are NOT requirements. Mathematical vectors, circuits, informative
signal traces, compartment boundaries and layered structures can do real visual
work. Count the information they convey, not the number of decorative objects.

Do NOT equate small area with token decoration. A compact scene that actually
explains a central causal or spatial relationship earns partial-depiction credit
even when prose dominates elsewhere. For example, a trajectory through walls and
radio paths can explain action/channel coupling. Distinguish its genuine
mechanistic contribution from an icon merely identifying the topic. Judge what
the visual teaches, then penalize the parts still left in prose. Do not infer
retention loss solely from mismatched layout, colors or scene size.

## Retention relative to reference

Score meaningful visual explanation retained through equivalent OR alternative
representations: 0 near-total loss; 1 substantial loss; 2 partial loss; 3 small
loss; 4 comparable or better. Identify concrete visual devices/relationships lost,
not a preference for identical artwork. A weak reference does not exempt a weak
candidate from the absolute coverage penalty. Do not reward copying scientific
errors or require figure-only facts absent from the supplied text scope.

Return this JSON for the candidate (and a separate report for the reference if
requested). No overall score; the scoring code calculates it:

```json
{
  "version": "visual-richness-v1",
  "coverage_level": 0,
  "reference_retention_level": 0,
  "visible_evidence": ["Localized observation of what the picture actually depicts"],
  "missing_visual_explanation": ["Central meaning left in prose or lost relative to the reference"],
  "uncertain": false
}
```

## Applied scoring policy

Absolute factors for levels 0..4: **0.10, 0.20, 0.40, 0.70, 1.00**.
Reference-retention factors for levels 0..4: **0.10, 0.25, 0.50, 0.80, 1.00**.

**Final score = content/flaw score × min(absolute factor, retention factor).**

Thus a 100/100 text-and-box summary becomes at most 10/100; token illustration
at most 20; partial visual explanation at most 40. Relative loss can reduce it
further. These are explicit strictness choices, not measured human preferences.
Content and visual requirements must BOTH pass. Missing or uncertain richness
reports produce no final score, never a silent high-score fallback.
