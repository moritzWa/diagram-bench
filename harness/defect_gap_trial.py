#!/usr/bin/env python3
"""Two reviewed images: excessive gaps and separate non-scored clarity candidates."""
import argparse
import html
import json
import shutil
import time
import defect_calibration as C
import defect_holdout as H
ROOT=C.ROOT
OUT=ROOT/"runs/defect_gap_trial_v1"
ADDITION="""
7 CONNECTOR LABEL CUTOUTS: A deliberate gap around an inline connector label is valid.
Inspect whether the blank cutout extends conspicuously beyond the label plus modest
clearance, making the route look unnecessarily broken or leaving detached stubs.
Report visible excessive gaps as minor if the route remains clear; major only if its
connectivity becomes ambiguous. Do not flag normal dash spacing, intentional inhibited
routes, or ordinary label clearance just because there is a gap. Locate the gap and
describe the visible imbalance.

SEPARATE, NON-SCORED EXPLANATORY CLARITY REVIEW:
Also return a top-level clarity_observations list, separate from defects. Each entry
has id, bbox, location, evidence, possible_reading, uncertain (boolean). Empty is valid.
Inspect whether a visible relation's meaning can be recovered from nearby labels,
the legend and standard notation. An arrow need not carry a verb when its role is
already clear. For reciprocal arrows between broad processes, check whether the image
explains what is exchanged or how they influence one another, rather than only saying
they are interconnected. Report an unclear relation only as a clarity candidate, not
as a proven false scientific claim or a rendering defect. Consider headings and remote
labels before saying an explanation is absent; mention plausible labels and whether
their association is weak. T-bars conventionally mean inhibition/suppression, not broken
arrowheads. Check the visible legend. Do not demand arrowheads on valid inhibition bars.
No paper or reference is supplied: do not infer unsupported scientific facts.
"""

def prepare():
    if (OUT/"plan.json").exists():return
    prior=json.loads((ROOT/"runs/defect_fresh_v1/plan.json").read_text());jobs=[]
    for name in prior["inputs"]:
        original=next(j for j in prior["jobs"] if j["diagram"]==name)
        job=dict(original);job["id"]=name+"__openai__gpt-6.2-astra__gaps_clarity";job["repeat"]=1
        job["condition"]="gaps_plus_separate_clarity"
        old=(ROOT/"runs/defect_fresh_v1/jobs"/original["id"]/"prompt.txt").read_text()
        prompt=old.replace(C.SCHEMA,ADDITION+C.SCHEMA)
        assert ADDITION in prompt
        folder=OUT/"jobs"/job["id"];folder.mkdir(parents=True,exist_ok=True)
        (folder/"prompt.txt").write_text(prompt);job["prompt_sha256"]=C.sha(folder/"prompt.txt")
        jobs.append(job)
    C.save(OUT/"plan.json",{"created_at":time.time(),"scope":"Two now-reviewed calibration images; no fresh validation claim. Two calls only; 50-figure batch stopped.","inputs":prior["inputs"],"jobs":jobs,"call_count":2,"clarity_separate_not_scored":True,"annotated_screenshots_attached":False})

def review():
    plan=json.loads((OUT/"plan.json").read_text())
    for name in plan["inputs"]:
        dest=OUT/"inputs"/name/"image.png"
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(next(j for j in plan["jobs"] if j["diagram"]==name)["images"][0],dest)
    H.OUT=OUT;page=ROOT/"viewer/defect_gap_review.html"
    H.review(page)
    text=page.read_text().replace("Two held-out drawings: inspect the defects","Reviewed pair: gaps and relationship clarity")
    text=text.replace("Two isolated calls per drawing, using the frozen calibration prompt.","One revised call per drawing after your feedback. Calibration rechecks, not fresh validation.")
    text=text.replace("held out from calibration, not from all earlier project work.","previously reviewed image; clarity is separate from defect counts.")
    text=text.replace("Mean inventory estimate:","Single-pass inventory estimate:")
    text=text.replace("diagram-defect-holdout-v1","diagram-defect-gap-review-v1")
    sections=[]
    for job in plan["jobs"]:
        r=json.loads((OUT/"jobs"/job["id"]/"report.json").read_text())
        items=r.get("clarity_observations",[])
        assert isinstance(items,list)
        sections.append("<h3>"+html.escape(plan["inputs"][job["diagram"]]["title"])+"</h3>")
        for item in items:
            sections.append("<p><strong>"+html.escape(str(item.get("location","")))+"</strong>: "+html.escape(str(item.get("evidence","")))+"<br>Possible reading: "+html.escape(str(item.get("possible_reading","")))+"</p>")
        if not items:sections.append("<p>No clarity candidates reported.</p>")
    text=text.replace('<main id="root">','<section style="padding:24px"><h2>Relationship clarity, not included in defect counts</h2>'+"".join(sections)+'</section><main id="root">')
    page.write_text(text)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("command",choices=["prepare","run","review"]);a=p.parse_args();C.OUT=OUT
    if a.command=="prepare":prepare()
    elif a.command=="review":review()
    else:
        C.run();review()
