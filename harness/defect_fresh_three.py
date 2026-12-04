#!/usr/bin/env python3
"""Three fresh examples with byte-identical latest gap/clarity prompt."""
import argparse
import html
import json
import defect_calibration as C
import defect_fresh as F
import defect_holdout as H
ROOT=C.ROOT
OUT=ROOT/"runs/defect_fresh_three_v1"
PAGE=ROOT/"viewer/defect_fresh_three.html"

def configure():
    F.OUT=OUT;F.CASE_COUNT=3;F.SEED=2026112703
    F.PROMPT_SOURCE=ROOT/"runs/defect_gap_trial_v1/jobs/case01__openai__gpt-6.2-astra__gaps_clarity/prompt.txt"
    C.OUT=OUT;H.OUT=OUT

def review():
    H.review(PAGE,fresh=True)
    text=PAGE.read_text().replace("Two fresh drawings: revised checks","Three fresh drawings: latest checks")
    text=text.replace("two held-out cases","three fresh cases")
    text=text.replace("revised clearance and arrow-construction prompt", "latest clearance, arrow-construction, excessive-gap and separate clarity prompt")
    text=text.replace("diagram-defect-fresh-v1","diagram-defect-fresh-three-v1")
    plan=json.loads((OUT/"plan.json").read_text());parts=[]
    for name,meta in plan["inputs"].items():
        parts.append("<h3>"+html.escape(meta["title"])+"</h3>")
        for job in plan["jobs"]:
            if job["diagram"]!=name:continue
            report=json.loads((OUT/"jobs"/job["id"]/"report.json").read_text())
            assert isinstance(report.get("clarity_observations"),list), "Clarity field missing or invalid"
            parts.append("<h4>Pass "+str(job["repeat"])+"</h4>")
            for item in report["clarity_observations"]:
                parts.append("<p><strong>"+html.escape(str(item.get("location","")))+"</strong>: "+html.escape(str(item.get("evidence","")))+"<br>Possible reading: "+html.escape(str(item.get("possible_reading","")))+"<br>Uncertain: "+html.escape(str(item.get("uncertain")))+"</p>")
            if not report["clarity_observations"]:parts.append("<p>No clarity suggestions.</p>")
    text=text.replace('<main id="root">','<section style="padding:24px"><details><summary>Separate explanatory-clarity suggestions (not counted as drawing defects)</summary>'+"".join(parts)+'</details></section><main id="root">')
    PAGE.write_text(text)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("command",choices=["prepare","run","review"]);args=p.parse_args()
    configure()
    if args.command=="prepare":F.prepare()
    elif args.command=="review":review()
    else:
        C.run()
        plan=json.loads((OUT/"plan.json").read_text())
        assert all((OUT/"jobs"/j["id"]/"report.json").exists() for j in plan["jobs"]), "Missing report; inspect preserved receipts"
        review()
