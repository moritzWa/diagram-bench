# generation_task

The prompt given to every candidate model. It is identical for all models and all diagrams except for the placeholders. There is no system prompt: the whole task is one user message, so that no model gets a different framing through provider-specific system handling.

Placeholders: `{{BRIEF}}` (verbatim; built by the rule in docs/scoring_spec.md, "Brief construction"; example in examples/scdnm/brief_figure1.md), `{{CANVAS_W}}` (1600), `{{CANVAS_H}}` (1600 times the original's height over width, rounded), `{{FLOOR_PX}}`, `{{SUB_FLOOR_PX}}`, `{{MAX_RENDERS}}` (values in docs/scoring_spec.md, "Constants").

## Track A (blind, single shot): user message

```text
Draw a scientific figure as an SVG.

Below is the BRIEF for one figure of a research paper, copied verbatim from the paper's source (LaTeX or Markdown markup included): the paper's abstract, the figure's caption, and the full text of every section of the paper that refers to the figure or that the figure takes content from. The figure itself has been removed. Your task is to draw it: one diagram that shows what the caption says this figure shows, with the content that the sections give for it.

<<<BRIEF
{{BRIEF}}
BRIEF>>>

WHAT TO DRAW

- The caption says what the figure is about. The sections hold its content. Each section is in the BRIEF because it refers to the figure or because the figure shows something from it.
- Show every component, connection, grouping and stated setting that the BRIEF describes as part of this figure's content. Where the BRIEF defines a component by a formula, show the formula with that component.
- The BRIEF also contains text that is not this figure's content, such as results reported in the abstract or descriptions of other figures and tables. That text does not have to appear.
- Show only what the BRIEF supports. Do not add components, connections, formulas, numbers or claims from general knowledge of the field or from what such systems usually contain. A title, a legend for your own encodings and generic tags such as "Input" and "Output" are fine.
- The layout is your decision. There is no reference layout: any arrangement that is correct and easy to read is acceptable.

OUTPUT FORMAT (hard requirements)

- Reply with one complete, standalone SVG document and nothing else: no explanation, no markdown fence. Your reply starts with `<svg` and ends with `</svg>`.
- Root element: `<svg xmlns="http://www.w3.org/2000/svg" width="{{CANVAS_W}}" height="{{CANVAS_H}}" viewBox="0 0 {{CANVAS_W}} {{CANVAS_H}}">`. Everything must lie inside this canvas. It is rendered at exactly {{CANVAS_W}} by {{CANVAS_H}} pixels on a white background.
- Self-contained. No `<image>`, `<script>`, `<foreignObject>` or animation. No reference to anything outside the document: no external files, stylesheets, fonts or links. Internal `<defs>`, `<marker>`, gradients and a `<style>` element are allowed.
- All text is real SVG text (`<text>` and `<tspan>`), never outlines or paths. Use only the generic font families `sans-serif`, `serif` and `monospace`. They are rendered with fonts that have the metrics of Arial, Times New Roman and Courier New.
- Mathematics is written with Unicode characters, and subscripts and superscripts are `<tspan>` elements with a `dy` offset and a smaller font size. No LaTeX markup and no MathML.
- No text smaller than {{FLOOR_PX}} px. Subscripts and superscripts no smaller than {{SUB_FLOOR_PX}} px.

HOW IT IS EVALUATED

The rendered image is inspected for flaws in three areas: fidelity to the BRIEF (everything the figure should show is present and correct, and nothing unsupported is added), legibility (no overlapping, clipped, undersized or low-contrast text) and layout (connections that can be followed, clear grouping, sensible use of the canvas). The inspection is strict: a single overlapping label, a single arrow to the wrong element or a single invented detail counts as a flaw. It is also tested whether a reader who sees only your image, without the caption or the text, can answer questions about the content. The detailed checklist is not disclosed.
```

## Track B (render tool): the same message, followed by this paragraph

```text
RENDER TOOL

You have a tool named `render`. It takes an SVG document and returns the PNG image of that document, rendered exactly as the evaluation renders it (same size, fonts and background), or an error message if the document cannot be rendered. You may call it at most {{MAX_RENDERS}} times. Use the renders to look at your own drawing and fix what you find: overlapping or clipped text, arrows that miss their elements, crowded or empty regions, anything that is hard to read. When you are satisfied, or when no renders are left, reply with the final SVG in the output format above. Only that final reply is evaluated. It does not have to be identical to a version you rendered.
```

Tool definition for track B (provider-neutral):

```json
{
  "name": "render",
  "description": "Render an SVG document to a PNG image exactly as the evaluation does. Returns the image, or an error message if the SVG cannot be rendered. Each call uses one of the allowed renders.",
  "input_schema": {
    "type": "object",
    "additionalProperties": false,
    "required": ["svg"],
    "properties": {
      "svg": { "type": "string", "description": "The complete SVG document." },
      "crop": {
        "type": "array",
        "items": { "type": "number" },
        "minItems": 4,
        "maxItems": 4,
        "description": "Optional [x, y, width, height] in canvas pixels. If given, the result also contains this region at 2x magnification."
      }
    }
  }
}
```

The tool result is the PNG (plus the 2x crop if requested) and one line of text: `render k of {{MAX_RENDERS}}, n left`. After the last allowed render, further calls return `no renders left` and no image.

## Harness notes

- Same message, same sampling settings (provider defaults) and same output-token budget for every model. Reasoning or thinking settings are a per-model configuration that is recorded and reported, not something the prompt mentions.
- Extraction: the answer is the text from the first `<svg` to the last `</svg>` of the final reply. A surrounding markdown fence is stripped. Nothing else is repaired.
- A reply with no parseable SVG, or one that violates a hard requirement the harness can test (wrong canvas size or viewBox, `<image>`, `<script>`, `<foreignObject>`, external references, no `<text>` elements at all), is a `format_failure`: `flawless_pass = false`, `graded_score = 0`, `comprehension_score = 0`, no judge calls. It stays in every denominator.
- Rendering is the same for every candidate: one rasterizer, fixed fonts (metric-compatible with Arial, Times New Roman, Courier New; any other family falls back to the sans-serif one), white background, 1x. The 2x crops for the judge come from the same rasterizer.
- The text size floors are stated to the candidate because they are checked as flaws. The per-diagram rubric, the question list and the flaw catalog are never shown.
- Tracks A and B are separate runs and are never pooled.
