#!/usr/bin/env python3
"""Two whole-image rechecks after user review. These are calibration, not held-out validation.
Only two calls. Does not restart the 50-figure batch or modify earlier results.
"""
import json
import time
from pathlib import Path
import defect_calibration as C

ROOT=C.ROOT
OUT=ROOT/"runs/defect_clearance_trial_v1"
ADDITION="""
ADDITIONAL EXPLICIT DRAWING CHECKS:
4 CLEARANCE / PADDING: Inspect label edges and adjacent enclosing or unrelated shapes.
Report a label touching or nearly touching a box edge with no clear breathing room, even
when its letters remain readable. Include connector annotations squeezed between a shaft
and a neighboring box. Report neighboring boxes that unintentionally touch or overlap
when they should read as separate objects. Do not require generous padding everywhere.
Arrowheads intentionally touching target boundaries are valid; a deliberate shared
container edge or standard mathematical notation is not inherently wrong.
Use minor for a cramped but readable arrangement; major only for obscured text or ambiguity.
5 ARROW CONSTRUCTION: Inspect the physical shaft/head join, separately from connectivity.
A shaft should approach the back/base of its arrowhead, not enter its side. Look for
arrowheads immediately attached to a right-angle bend without a discernible final shaft,
detached or isolated heads with effectively no visible shaft, and inconsistent branches
where parallel intended relations visibly lose their shafts or heads. A clear compact
arrow is not wrong solely because it is short. A plain undirected connector may be valid;
do not automatically require every line to have an arrowhead.
6 STRAY MARKS: Look for small extra arrows, duplicated directional glyphs or isolated
marks near another connector that have no clear endpoints or distinct explanatory role.
One intentional double-headed route is legitimate. A second disconnected glyph can be a
separate defect if it introduces visual clutter or uncertainty. If its intended role
cannot be established from the image, mark uncertain rather than inventing intent.
Do not merge different incidents into one vague issue. Do not flag the same padding
incident twice under different category names. Record visible evidence even for minor
presentation defects. Do not claim an error merely because a design could look prettier.
"""

def prepare():
    if (OUT/"plan.json").exists():return
    previous=json.loads((ROOT/"runs/defect_holdout_v1/plan.json").read_text())
    jobs=[]
    for name in previous["inputs"]:
        source=next(j for j in previous["jobs"] if j["diagram"]==name)
        j=dict(source);j["id"]=name+"__openai__gpt-6.2-astra__clearance";j["condition"]="specific_plus_clearance";j.pop("repeat",None)
        old=(ROOT/"runs/defect_holdout_v1/jobs"/source["id"]/"prompt.txt").read_text()
        prompt=old.replace(C.SCHEMA,ADDITION+C.SCHEMA)
        assert ADDITION in prompt
        folder=OUT/"jobs"/j["id"];folder.mkdir(parents=True,exist_ok=True)
        (folder/"prompt.txt").write_text(prompt);j["prompt_sha256"]=C.sha(folder/"prompt.txt")
        jobs.append(j)
    C.save(OUT/"plan.json",{"scope":"Two user-reviewed examples only. Adapted after feedback, not independent validation.","call_count":2,"inputs":previous["inputs"],"jobs":jobs,"created_at":time.time(),"image_only":True,"annotated_screenshots_attached":False,"previous_results_preserved":True})

if __name__=="__main__":
    C.OUT=OUT
    prepare();C.run()
