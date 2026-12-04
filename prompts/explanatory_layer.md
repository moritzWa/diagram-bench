# Explanatory layer extraction (draft v4, no layout, required setting point)

Input: one published scientific figure (image) and the paper text about it (the BRIEF). Output: the points about the subject that the figure makes clear and the text does not state in words, or states only in passing.

What changed from v3 (kept in explanatory_layer_v3.md): the first point must now state the setting, because v3 lists skipped it and the redraws lost their tissue, cell and device context.

What changed from v2 (kept in explanatory_layer_v2.md): v2 points could describe the picture, so they gave away the figure's layout (panel names, columns, "drawn as a loop"). v3 points describe the subject only, so a drawer must choose its own layout.

## Instructions

1. Look at the image closely. Read the BRIEF.
2. Find what the figure adds about the subject. Typical kinds:
   - a relationship: one thing followed through several stages, a loop that closes on itself, one source that reaches several targets, where something happens and what contains what;
   - a shared identity: the same entity or mark taking part in several places or roles;
   - an order or sequence of events that the text mentions only in passing;
   - what is established and what is only proposed, and which links carry that status;
   - the physical or anatomical setting, as facts about the subject (which layer lies next to which, where a part sits relative to another), not as a picture;
   - a part shared between two sub-processes, or a link between two things the text treats separately;
   - something the text centers on that the figure leaves out.
3. Write 5 to 8 points. Each is one sentence and a claim about the subject: X leads to Y, X is shared by A and B, X happens at Y, X is only proposed.
   **Point 1 is required and is the setting.** If the subject happens in a physical place (a body, tissue, cell, organ, device, plant, environment), say where it happens and what contains what or lies next to what, at every scale that matters (for example organ, tissue layer, cell, compartment, component). State this as facts about the subject. If the subject happens in a computation, a system or an argument, say what kinds of things it relates and what lies inside its boundary and what outside. Never say it is a picture of that place.
4. Hard rule: never describe the picture or its layout. Do not mention panels, letters, sections, columns, rows, boxes, arrows, icons, colors, line styles, legends, the figure's own subdivisions, or any position such as top, bottom, left or right. If the paper's text itself names stages (for example initiation and amplification), you may use those names as content, but not how they are arranged on the page. Test: someone must be able to redraw the figure in a completely different arrangement from your points alone.
5. Include only what is visible in the figure. Do not add facts from general knowledge. Do not restate the caption.
6. For each point say whether the text states it "not at all", "in passing" or "clearly". Drop points the text states clearly.

## Output

Write only a JSON file:

```json
{"figure_id": "...", "points": [{"point": "...", "in_text": "not at all | in passing"}]}
```
