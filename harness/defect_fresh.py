#!/usr/bin/env python3
"""Fresh pair, frozen revised prompt, two independent whole-image calls each."""
import argparse
import json
import random
import shutil
import time
from pathlib import Path
from PIL import Image
import defect_calibration as C
import defect_holdout as H

ROOT=C.ROOT
OUT=ROOT/"runs/defect_fresh_v1"
CASE_COUNT=2
SEED=2026112701
PROMPT_SOURCE=ROOT/"runs/defect_clearance_trial_v1/jobs/case01__openai__gpt-6.2-astra__clearance/prompt.txt"

def prepare():
    if (OUT/"plan.json").exists():
        print("Existing frozen plan unchanged", flush=True)
        return
    figures={f["id"]:f for f in json.loads((ROOT/"browser/frozen_selection.json").read_text())["figures"]}
    excluded=set(json.loads((ROOT/"viewer/inspection50.sample.json").read_text())["ids"])
    # Conservative exclusion: any figure ID mentioned in earlier visual/defect run
    # paths or JSON metadata, plus the earlier ten-row pilot. No image inspection.
    excluded.update(r["row_id"] for r in json.loads((ROOT/"runs/subscription_10/index.json").read_text())["rows"])
    for folder in ROOT.joinpath("runs").iterdir():
        if not folder.is_dir() or folder==OUT or not (folder.name.startswith("defect_") or folder.name.startswith("bench_visual")):
            continue
        for p in folder.rglob("*"):
            for fid in figures:
                if fid in str(p):excluded.add(fid)
            if p.suffix==".json" and p.stat().st_size<10_000_000:
                data=json.loads(p.read_text())
                # Candidate/exclusion lists in frozen plans are not evaluated images.
                if isinstance(data,dict):
                    data={k:v for k,v in data.items() if k not in ("eligible_ids","excluded_ids")}
                text=json.dumps(data)
                excluded.update(fid for fid in figures if fid in text)
    eligible=sorted(fid for fid in figures if fid not in excluded and (ROOT/"runs/bench_v1/openai__gpt-6.1-sol"/fid/"redraw.png").exists())
    selected=random.Random(SEED).sample(eligible,CASE_COUNT)
    source_prompt=PROMPT_SOURCE
    prompt=source_prompt.read_bytes()
    inputs={};jobs=[]
    for number,fid in enumerate(selected,1):
        name=f"case{number:02d}"
        source=ROOT/"runs/bench_v1/openai__gpt-6.1-sol"/fid/"redraw.png"
        image=OUT/"inputs"/name/"image.png"
        image.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,image)
        with Image.open(image) as im:size=list(im.size)
        inputs[name]={"figure_id":fid,"title":figures[fid]["title"],"source_image":str(source.relative_to(ROOT)),"image_sha256":C.sha(image),"size":size}
        for repeat in (1,2):
            jid=f"{name}__openai__gpt-6.2-astra__pass{repeat}"
            folder=OUT/"jobs"/jid;folder.mkdir(parents=True,exist_ok=True)
            (folder/"prompt.txt").write_bytes(prompt)
            jobs.append({"id":jid,"diagram":name,"provider":"openai","model":"gpt-6.2-astra","effort":"high","condition":"frozen_revised_whole_image","repeat":repeat,"part":None,"images":[str(image)],"image_sha256":[C.sha(image)],"prompt_sha256":C.sha(source_prompt)})
    C.save(OUT/"plan.json",{"created_at":time.time(),"seed":SEED,"eligible_ids":eligible,"excluded_ids":sorted(excluded),"selection":"Random without inspecting images or results; outside earlier visual-evaluation and 50-sample rows","scope":f"Exactly {CASE_COUNT} fresh drawings, two independent calls each. 50-figure batch remains stopped.","prompt_source":str(source_prompt.relative_to(ROOT)),"prompt_sha256":C.sha(source_prompt),"inputs":inputs,"jobs":jobs,"call_count":2*CASE_COUNT,"crops":False,"annotated_inputs":False})
    print(json.dumps(inputs,indent=2),flush=True)

def review():
    H.OUT=OUT
    H.review(ROOT/"viewer/defect_fresh.html",fresh=True)

if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("command",choices=["prepare","run","review"]);args=a.parse_args()
    C.OUT=OUT
    if args.command=="prepare":prepare()
    elif args.command=="review":review()
    else:
        C.run()
        plan=json.loads((OUT/"plan.json").read_text())
        assert all((OUT/"jobs"/j["id"]/"report.json").exists() for j in plan["jobs"]), "Incomplete reports, inspect preserved receipts"
        review()
