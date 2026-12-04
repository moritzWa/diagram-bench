# Hint list for one figure (v5, brief, no layout)

Purpose: a short list that is given identically to every model that redraws this figure from the paper text. It holds only the important facts or relationships that the published figure shows and the paper text omits or leaves unclear. Layout and every visual choice stay with the model that draws.

Input: the published figure (image) and the paper text about it (the BRIEF: abstract, caption, and the sections that cite the figure).

## Instructions

1. View the image closely. Read the BRIEF.
2. Decide what the figure adds beyond the text. Typical kinds:
   - a relationship the text never states in one place: what leads to what, what is shared by several parts, what loops back, one thing followed through several stages;
   - a distinction the figure makes: established versus proposed, two competing outcomes, what happens in one case but not another;
   - where something happens, if the text leaves that unclear (inside which cell, tissue, device or system), stated as a fact about the subject;
   - something the text puts at the center that the figure leaves out or marks as not established.
3. Write 0 to 5 points. Fewer is better. Each point is one short sentence (25 words at most) and a claim about the subject.
   - If the text already makes a point clear, drop it.
   - Skip decoration, small labels, numbers the text gives, and anything about how the figure looks.
   - If the figure adds little beyond the text, write one or two points, or none. Then set "points" to [] and say why in "note". Never pad.
4. Never describe the picture. Do not mention panels, letters, sections, columns, rows, boxes, arrows, icons, shapes, colors, line styles, legends, or any position (top, bottom, left, right). Do not write "drawn", "shown as" or "depicted". Test: someone must be able to redraw the figure in a completely different arrangement from your points alone.
5. Include only what is visible in the figure. Do not add facts from general knowledge. Do not restate the caption.
6. For each point say whether the text states it "not at all" or "in passing". Drop points the text states clearly.

## Output

Write only this JSON file:

```json
{"figure_id": "...", "points": [{"point": "...", "in_text": "not at all | in passing"}], "note": "optional, one sentence"}
```

## How the list is used

Every model under test gets the same list for the same figure, verbatim, after the paper text, under the heading: "What the published figure makes clear beyond this text. These are required content. How to arrange and draw them is up to you."
