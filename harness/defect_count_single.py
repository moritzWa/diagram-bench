#!/usr/bin/env python3
"""One image-only counting test on the user-flagged region. No batch or SVG inspection."""
import json
from pathlib import Path
from PIL import Image
import criteria_v3_compare as C

OUT = C.ROOT / "runs/defect_count_single"
SYSTEM = """Inspect the second image, a detail region of the scientific diagram in the first image.
Judge rendered pixels only. No code, reference layout, model identity or annotated image is available.
Inventory and count opportunities for error INSIDE THE SECOND IMAGE, using the whole image only for context.
A label is one spatially distinct text block; wrapped lines in a block count once. Include headings, annotations and captions.
A connector is one source-to-target link; shared trunk segments are not separate connectors. Each branch-to-target is one link.
List every inspected label and connector with a stable ID and a short identifying description.
Then list individual visible drawing defects. Check text overlap/clipping/unintended spill outside its containing group,
text/arrow crowding, connector endpoints with visible gaps or incorrect landing, occluded/ambiguous routes and junctions.
Do not penalize intentional nesting, crossings without ambiguity, or arrowheads that clearly touch a target border.
The crop boundary is NOT a diagram boundary: do not count labels/lines cut by the crop as diagram defects.
Do not list a semantic/factual mistake as a drawing defect. No aesthetic or anti-box penalty.
Minor: visible defect, but the affected label/relationship remains clearly interpretable.
Major: label unreadable/obscured, or relationship ambiguous/disconnected/misleading due to its rendering.
Each independently affected item must have its own defect record. The SAME incident seen in two images counts once.
A defect can affect multiple inventory IDs. Rates will count each affected inventory item once at its highest severity;
the raw defect-event count will also be kept. Do not invent denominators; mark inventory_uncertain when counting is ambiguous.
Each defect needs a concrete location, pixel-visible evidence, severity and affected inventory IDs.
Do not infer a defect just because two elements are close: state which edges/letters overlap or which route is ambiguous.
Return strict JSON only:
{"inventory":{"labels":[{"id":"L1","description":"..."}],"connectors":[{"id":"C1","description":"..."}]},
"inventory_uncertain":false,"inventory_note":"...",
"defects":[{"id":"D1","kind":"...","location":"...","evidence":"...","severity":"minor","affected_ids":["L1"]}]}
An empty defects list is allowed. Enumerate thoroughly rather than grouping repeated defects into one vague complaint."""

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    C.OUT = OUT
    src = C.ROOT / "runs/bench_v1/openai__gpt-6-luna/arxiv-2607.09805-f2/redraw.png"
    with Image.open(src) as im:
        im.save(OUT / "image.png")
        im.crop((0, 590, 1600, 1000)).save(OUT / "detail.png")
    text, _ = C.call(OUT / "judge", "gpt-6-astra", "medium", "Inspect the unmarked detail region. Enumerate the labels and connectors, then the drawing defects. Return JSON only.", SYSTEM, [OUT / "image.png", OUT / "detail.png"], timeout=900)
    data = C.json_from(text)
    ids = {x["id"] for group in data["inventory"].values() for x in group}
    affected = {}
    for d in data["defects"]:
        assert d["severity"] in ("minor", "major")
        assert d["affected_ids"] and set(d["affected_ids"]) <= ids
        for i in d["affected_ids"]:
            if i not in affected or d["severity"] == "major": affected[i] = d["severity"]
    counts = {"events": {s: sum(d["severity"] == s for d in data["defects"]) for s in ("minor", "major")}}
    for group, items in data["inventory"].items():
        counts[group] = {"inspected": len(items), **{s: sum(affected.get(x["id"]) == s for x in items) for s in ("minor", "major")}}
        counts[group]["affected_rate"] = sum(x["id"] in affected for x in items) / len(items) if items else None
    data["counts"] = counts
    C.save(OUT / "report.json", data)
    print(json.dumps(data, indent=2), flush=True)

if __name__ == "__main__": main()
