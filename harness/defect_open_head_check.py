#!/usr/bin/env python3
"""Whole-image arrowhead audit, after broad inspection missed a reviewed join."""
import json
import time
import defect_calibration as C
ROOT=C.ROOT
OUT=ROOT/"runs/defect_open_head_check_v1"
PROMPT=C.COMMON+"""
This is a focused physical arrow-construction inspection, not a general text review.
Inspect every OPEN CHEVRON arrowhead individually, including return loops and group
boundary entries. Inventory all labels and connector branches as usual, then append
an open_head_audit list with one entry per visible open head: connector_id, bbox,
direction, incoming_shaft_direction, join_description, defective (boolean), uncertain.
For each head identify its tip, both wings and the incoming final shaft. Inspect the
last elbow and the short approach, not just whether its target can be guessed.
Ask whether a perpendicular elbow/shaft touches or nearly touches the side of a wing,
or coincides with the head while leaving no clean final approach from behind. A common
rendering flaw is a right-angle turn made inside the chevron's footprint, so the head
and a perpendicular piece of the route interfere. This applies to all directions.
Minor means awkward/interfering construction despite clear intended direction. A
near-touch with actual clearance should be uncertain rather than a certain defect.
Clean centred approaches, normal boundary contacts and ordinary chevron tips are valid.
Do not invent defects to fill a quota. Report only arrow-construction defects in the
defects list; put all the inspected clean heads in open_head_audit too. Keep a separate
empty clarity_observations list. Image only, no inferred scientific criticism.
"""+C.SCHEMA

if __name__=="__main__":
    C.OUT=OUT
    if not (OUT/"plan.json").exists():
        old=json.loads((ROOT/"runs/defect_connector_recheck_v1/plan.json").read_text())
        job=dict(next(j for j in old["jobs"] if j["diagram"]=="case02"))
        job["id"]="case02__openai__gpt-6.2-astra__open_head_audit"
        job["condition"]="dedicated_open_head_inventory"
        folder=OUT/"jobs"/job["id"];folder.mkdir(parents=True,exist_ok=True)
        (folder/"prompt.txt").write_text(PROMPT);job["prompt_sha256"]=C.sha(folder/"prompt.txt")
        C.save(OUT/"plan.json",{"created_at":time.time(),"scope":"One additional reviewed-image open-head inspection; calibration only. No annotations attached. No 50 batch.","inputs":{"case02":old["inputs"]["case02"]},"jobs":[job],"call_count":1})
    C.run()
