#!/usr/bin/env python3
"""Feedback-informed connector recheck on three reviewed images, not fresh validation."""
import argparse
import json
import time
import defect_calibration as C
import defect_fresh_three as V
import defect_holdout as H
ROOT=C.ROOT
OUT=ROOT/"runs/defect_connector_recheck_v1"
ADDITION="""
CONNECTOR-BY-CONNECTOR VERIFICATION, including minor flaws:
After the text/layout review, trace EVERY connector from its visible source through
each bend to its target. Include pale secondary, dashed, open-chevron, return-loop
and panel-edge routes. Do not stop after finding the most conspicuous problems.
For each route check all three independent properties:
A VISIBILITY AND LABEL CLEARANCE: Can both shaft and head be followed against the
actual background? A deliberately secondary route may be pale or dashed without being
wrong. Flag a visibly difficult-to-follow shaft/head, especially where it nearly merges
into the background, or its head almost touches unrelated nearby text. Readability
applies to connector marks as well as letters. Report localized evidence, not a demand
for all strokes to have identical contrast. Combine low visibility and head/text
clearance at the same endpoint into one incident rather than inflating the count.
B OPEN AS WELL AS FILLED HEADS: For each head inspect where the incoming final shaft
joins it. For open chevrons, the shaft should approach the centre from behind; a
perpendicular leg abutting a sloping side or a head whose bend coincides with its
side can be a minor construction defect even when its direction is clear. Compare
with nearby clean joins. Distinguish a genuinely interfering join from a near-touch
that still has visible clearance; mark the latter uncertain, not a definite error.
C SOURCE ATTACHMENT: Inspect the FIRST visible segment, not only the receiving head.
Does it visibly attach to its named source, boundary or output? A bare stub beginning
in the interior of a container without an identifiable internal source can be an
awkward minor attachment even if the general source panel is inferable. Standard
internal origins with an explicit local label are valid. Do not flag every internal
start or require boundary-only routing. Distinguish a source-attachment incident from
an already flagged head-at-target problem on the same long route.
Return any incidents through the existing defect schema, preserving uncertainty.
No minimum number of findings. An intact route and normal dashed gaps are not defects.
Keep explanatory clarity separate and non-scored as already requested.
"""

def prepare():
    if (OUT/"plan.json").exists():return
    previous=json.loads((ROOT/"runs/defect_fresh_three_v1/plan.json").read_text());jobs=[]
    for name in previous["inputs"]:
        original=next(j for j in previous["jobs"] if j["diagram"]==name)
        job=dict(original);job["id"]=name+"__openai__gpt-6.2-astra__connector_recheck";job["repeat"]=1
        job["condition"]="connector_visibility_open_heads_sources"
        prompt=(ROOT/"runs/defect_fresh_three_v1/jobs"/original["id"]/"prompt.txt").read_text()
        prompt=prompt.replace(C.SCHEMA,ADDITION+C.SCHEMA)
        assert ADDITION in prompt
        folder=OUT/"jobs"/job["id"];folder.mkdir(parents=True,exist_ok=True)
        (folder/"prompt.txt").write_text(prompt);job["prompt_sha256"]=C.sha(folder/"prompt.txt")
        jobs.append(job)
    C.save(OUT/"plan.json",{"created_at":time.time(),"scope":"Three feedback-reviewed calibration images, one revised call each, NOT independent validation. 50 batch stopped.","inputs":previous["inputs"],"jobs":jobs,"call_count":3,"annotated_screenshots_attached":False,"image_only":True,"previous_outputs_preserved":True})

def review():
    import shutil
    plan=json.loads((OUT/"plan.json").read_text())
    for name in plan["inputs"]:
        dest=OUT/"inputs"/name/"image.png";dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(next(j for j in plan["jobs"] if j["diagram"]==name)["images"][0],dest)
    V.OUT=OUT;H.OUT=OUT
    V.review()
    page=V.PAGE
    text=page.read_text().replace("Three fresh drawings: latest checks","Three reviewed drawings: connector detection recheck")
    text=text.replace("Two isolated calls per drawing", "One feedback-informed recheck per drawing")
    text=text.replace("randomly selected outside the 50-figure inspection sample and earlier visual-evaluation rows before these results were seen.","previously reviewed example, now used for calibration; not fresh validation.")
    text=text.replace("Mean inventory estimate:","Single-pass inventory estimate:")
    text=text.replace("diagram-defect-fresh-three-v1","diagram-defect-connector-recheck-v1")
    focused=ROOT/"runs/defect_open_head_check_v1/jobs/case02__openai__gpt-6.2-astra__open_head_audit/report.json"
    if focused.exists():
        report=json.loads(focused.read_text());report["pass"]="Focused arrows"
        payload=json.dumps([report],ensure_ascii=True).replace("<", "\u003c")
        text=text.replace('<script src="defect_overlays.js">','<script>cases.find(c=>c.name==="case02").supplemental_reports='+payload+';</script><script src="defect_overlays.js">')
    page.write_text(text)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("command",choices=["prepare","run","review"]);a=p.parse_args();C.OUT=OUT
    if a.command=="prepare":prepare()
    elif a.command=="review":review()
    else:C.run();review()
