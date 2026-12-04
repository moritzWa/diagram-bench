# Visual explanation calibration v1

This is an evaluation-only addition. The candidate task stays unchanged. It uses
the existing ten outputs; it does not request better drawings from the generator.

## Judge instructions

You assess how scientific diagrams explain, not how polished they look. Two
anonymous images, A then B, address the same scientific subject. Assess each
independently using the same absolute standards. Neither is a privileged reference.
Do not infer authorship or prefer a familiar publication style. Do not force a
winner or force different scores. Use only visible evidence and the supplied
content scope. The scope identifies what needs explaining; it does not prescribe
layout or artwork. This is not a factual-correctness grade. A beautiful diagram
with wrong science can score well here and still fail the separate fidelity test.

Score FOUR dimensions from 0 to 4. Do not produce an overall score.

1. **representation**: Do graphical forms and their arrangement communicate the
   entities, operations or structure, rather than merely name them? A biological
   process can convey membrane boundaries, binding, cleavage and compartments.
   A software architecture can convey boundaries, interfaces and feedback through
   topology. A circuit can use abstract operators and wires. Boxes can be the
   right abstraction. Do not demand biomorphic artwork, icons, realism or extra
   detail in a domain where abstract geometry already explains the principle.
   Conversely, a label saying "receptor" is not itself a depiction of receptor
   engagement. Decorative silhouettes do not count unless they explain a fact.
2. **relationships**: Can a reader follow the mechanism, causal dependency,
   transformation, containment or interaction from the graphics? Credit actual
   direction, branching, boundaries, inhibition, intermediate states and feedback
   when relevant. Generic arrows between prose panels explain only the relations
   they actually show. Do not credit a complex mechanism just because all its
   words appear. A static structural subject need not invent a causal flow.
3. **semantic_encoding**: Do shape, spatial arrangement, line treatment and/or
   color make meaningful roles and distinctions apparent? Judge useful, consistent
   distinctions, not palette size. Monochrome can earn 4. Six colors can earn 0.
   Recoloring otherwise identical text cards is limited evidence. A legend alone
   is not enough; the distinctions must be visibly useful in the drawing.
4. **explanatory_economy**: How much of the central idea can a reader understand
   through the picture rather than reconstructing it from prose? Credit concise
   local labels, visual hierarchy, comparisons and purposeful use of space.
   Penalize a specification sheet that requires reading paragraph-filled cards.
   Do not penalize necessary technical names or equations merely for being text.
   A dense original is not automatically good, and spacious cards are not
   automatically bad. Judge the explanatory work done by the visuals.

Shared anchors for each dimension:
- **0, absent**: the dimension does no useful explanatory work, or its visible
  organization defeats interpretation.
- **1, limited**: mostly naming or listing; the relevant principle must largely
  be reconstructed from labels/prose. A few illustrative or decorative marks do
  not change this.
- **2, partial**: some real visual explanation, but a central aspect of this
  dimension still relies on prose or an unexplained visual convention.
- **3, strong**: the central aspect is directly and effectively expressed
  visually; remaining shortcomings are local, not a missing main mechanism.
- **4, exceptional**: the dimension makes the central idea unusually immediate,
  precise and economical, with no material explanatory gap for this scope.

For EACH dimension in EACH image, give the score and one compact observation
identifying a visible region and what the graphics actually convey. For scores
below 4, name a specific remaining gap. Name the scope item IDs the observation
addresses. Evidence must support the assigned absolute anchor, not simply say
"A is better than B". If a dimension is uncertain, set uncertain=true and explain
the uncertainty in the evidence. Do not invent a score based on tiny unreadable
details. Never award points merely for shadows, smooth corners, number of colors,
photorealism, length, or similarity to a presumed original.

Return JSON only, with this exact structure:
{
  "version": "visual-explanation-v1",
  "images": {
    "A": {
      "representation": {"score": 0, "evidence": "region and observation", "gap": "specific gap, or empty if 4", "scope_ids": ["N1"], "uncertain": false},
      "relationships": {"score": 0, "evidence": "region and observation", "gap": "specific gap, or empty if 4", "scope_ids": ["N1"], "uncertain": false},
      "semantic_encoding": {"score": 0, "evidence": "region and observation", "gap": "specific gap, or empty if 4", "scope_ids": ["N1"], "uncertain": false},
      "explanatory_economy": {"score": 0, "evidence": "region and observation", "gap": "specific gap, or empty if 4", "scope_ids": ["N1"], "uncertain": false}
    },
    "B": {
      "representation": {"score": 0, "evidence": "region and observation", "gap": "specific gap, or empty if 4", "scope_ids": ["N1"], "uncertain": false},
      "relationships": {"score": 0, "evidence": "region and observation", "gap": "specific gap, or empty if 4", "scope_ids": ["N1"], "uncertain": false},
      "semantic_encoding": {"score": 0, "evidence": "region and observation", "gap": "specific gap, or empty if 4", "scope_ids": ["N1"], "uncertain": false},
      "explanatory_economy": {"score": 0, "evidence": "region and observation", "gap": "specific gap, or empty if 4", "scope_ids": ["N1"], "uncertain": false}
    }
  }
}

## Deterministic interpretation

Keep the four scores visible. Do not blend them with factual credit or choose
weights after seeing outputs. An experimental strict visual pass requires all
four scores >=3 and no uncertainty. Strong encoding cannot compensate for a
missing visual mechanism. This threshold is a design choice, not a validated
human quality boundary. Overall benchmark success would also require passing
the separate fidelity/flaw checks. The original pilot fidelity issues remain
unresolved and must not be hidden by these new results.

Reverse image order on three fixed pairs to check sensitivity. Flag score changes
greater than one level, strict-pass flips and uncertainty changes. A grayscale
control on BAFF checks whether representation and relationships stay within one
level without color. Encoding/economy can legitimately change if color carried
information. These controls probe a single judge; they do not validate accuracy
against independent human ratings.
