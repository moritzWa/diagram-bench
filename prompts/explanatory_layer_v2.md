# Explanatory layer extraction (draft v2, untested beyond five figures)

v2 (Nov 20) adds four kinds of point (physical setting, legend identity, established vs proposed, shared parts) after comparing model-written and hand-written lists: the model lists missed the ridge cross-section in the optics figure, the cell-type legend in the SSd figure and the icon key in the nanoreactor figure. Hand-written lists missed the established-vs-proposed marking and a few cross-links. Not yet rerun with v2.

Input: one published scientific figure (image) and the paper text about it (the BRIEF). Output: the points the figure explains that the text does not state in words, or states only in passing.

## Instructions

1. Look at the image closely. Read the BRIEF.
2. Find what the figure adds. Typical kinds:
   - a relationship that the arrangement shows (one object followed through stages, a loop that closes, one signal reaching several targets, a place where something happens, what sits inside what);
   - a repeated element that ties parts together (the same mark or color in several places);
   - an order or sequence the text only describes in passing;
   - a distinction the figure draws between established and proposed, or between two outcomes;
   - something the text centers on that the figure leaves out;
   - the physical setting or geometry the figure places things in (a cross-section, a tissue layer, a membrane, an organ, a device) and where each part sits in it;
   - a legend, icon key or repeated icon that gives each type of thing one identity across the figure;
   - how the figure marks what is established versus proposed (line style, fading, a symbol), and which links carry that mark;
   - a link between two parts the text treats separately (for example a part that is shared between two sub-processes).
3. Write 4 to 7 points. Each is one sentence stating the content or relationship. Do not describe drawing style and do not say what to draw.
4. Include only what is visible in the figure. Do not add facts from general knowledge. Do not restate the caption.
5. For each point also say whether the text states it "not at all", "in passing" or "clearly". Drop points the text states clearly.

## Output

Write only a JSON file:

```json
{"figure_id": "...", "points": [{"point": "...", "in_text": "not at all | in passing"}]}
```
