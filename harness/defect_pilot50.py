#!/usr/bin/env python3
"""Frozen, subscription-only 50-row defect pilot. No regeneration or paid fallback."""
import argparse
import json
import shutil
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
import defect_calibration as C

ROOT=C.ROOT
OUT=ROOT/"runs/defect_pilot50_v1"
MODELS=["original","openai__gpt-6.1-sol","openai__gpt-6.2-astra","openai__gpt-6.2-sol","openai__gpt-6-luna","anthropic__claude-fable-5-2","anthropic__claude-opus-5-5","anthropic__claude-sonnet-5-5","anthropic__claude-haiku-5-5"]
PROMPTS={
 "broad":ROOT/"runs/defect_connector_recheck_v1/jobs/case01__openai__gpt-6.2-astra__connector_recheck/prompt.txt",
 "focused":ROOT/"runs/defect_open_head_check_v1/jobs/case02__openai__gpt-6.2-astra__open_head_audit/prompt.txt",
}

def parse_pilot(text):
    """Stray graphical marks need not affect an inventoried label or connector."""
    data=json.loads(text[text.find("{"):text.rfind("}")+1])
    assert isinstance(data.get("defects"),list) and isinstance(data.get("inventory"),dict)
    ids=set()
    for group in ["labels","connectors"]:
        assert isinstance(data["inventory"].get(group),list)
        for item in data["inventory"][group]:
            assert item["id"] not in ids;ids.add(item["id"])
    for defect in data["defects"]:
        assert defect["severity"] in ["minor","major"] and defect.get("evidence")
        assert isinstance(defect.get("affected_ids"),list) and set(defect["affected_ids"])<=ids
        bbox=defect["bbox"]
        assert len(bbox)==4 and all(isinstance(x,(int,float)) and 0<=x<=1000 for x in bbox)
        assert bbox[0]<=bbox[2] and bbox[1]<=bbox[3]
    assert isinstance(data.get("clarity_observations"),list)
    return data

def prepare():
    if (OUT/"plan.json").exists():
        print("Frozen pilot plan exists, unchanged",flush=True);return
    sample=json.loads((ROOT/"viewer/inspection50.sample.json").read_text())
    ids=sample["ids"];assert len(ids)==len(set(ids))==50
    figures={f["id"]:f for f in json.loads((ROOT/"browser/frozen_selection.json").read_text())["figures"]}
    prompts={k:p.read_bytes() for k,p in PROMPTS.items()}
    jobs=[];inputs={};skips=[]
    for fid in ids:
        for model in MODELS:
            folder=ROOT/"runs/bench_v1"/model/fid
            source=ROOT/"browser"/figures[fid]["image"] if model=="original" else folder/"redraw.png"
            receipt=json.loads((folder/"receipt.json").read_text()) if (folder/"receipt.json").exists() else {}
            if not source.exists():
                refused="provider.content-filter" in str(receipt.get("error",""))
                skips.append({"figure_id":fid,"candidate":model,"reason":"refusal" if refused else "missing_image","generation_error":receipt.get("error")})
                continue
            name=f"drawing{len(inputs)+1:04d}"
            # Judge paths do not disclose candidate identity or paper ID.
            image=OUT/"inputs"/name/"image.png";image.parent.mkdir(parents=True,exist_ok=True)
            with Image.open(source) as im:
                im.convert("RGB").save(image);size=list(im.size)
            inputs[name]={"figure_id":fid,"candidate":model,"title":figures[fid]["title"],"source_image":str(source.relative_to(ROOT)),"source_sha256":C.sha(source),"image_sha256":C.sha(image),"size":size}
            for kind,repeat in [("broad",1),("broad",2),("focused",1)]:
                jid=f"{name}__{kind}{repeat}";dest=OUT/"jobs"/jid;dest.mkdir(parents=True,exist_ok=True)
                (dest/"prompt.txt").write_bytes(prompts[kind])
                jobs.append({"id":jid,"diagram":name,"provider":"openai","model":"gpt-6.2-astra","effort":"high","condition":kind,"repeat":repeat,"part":None,"images":[str(image)],"image_sha256":[C.sha(image)],"prompt_sha256":C.sha(PROMPTS[kind])})
    C.save(OUT/"plan.json",{"created_at":time.time(),"authorization":"User: ok let's do the 50 fig pilot now","sample":sample,"scope":"50 fixed figure IDs, eight generated models plus published baselines. Two broad estimates and one focused open-head check per available image.","models":MODELS,"prompt_sources":{k:str(p.relative_to(ROOT)) for k,p in PROMPTS.items()},"prompt_sha256":{k:C.sha(p) for k,p in PROMPTS.items()},"inputs":inputs,"skips":skips,"jobs":jobs,"call_count":len(jobs),"image_only":True,"crops":False,"paid_api_fallback":False,"max_parallel":2,"clarity_separate_not_scored":True,"focused_not_pooled_into_denominator":True,"penalty_weights":None})
    print(f"Frozen {len(ids)} figures, {len(inputs)} images, {len(skips)} skipped outputs, {len(jobs)} subscription calls",flush=True)

def summarize():
    plan=json.loads((OUT/"plan.json").read_text());drawings={};errors=[]
    for name,meta in plan["inputs"].items():
        reports={}
        for kind,repeat in [("broad",1),("broad",2),("focused",1)]:
            jid=f"{name}__{kind}{repeat}";p=OUT/"jobs"/jid/"report.json"
            if p.exists():
                d=json.loads(p.read_text())
                reports[f"{kind}{repeat}"]={"report":str(p.relative_to(ROOT)),"labels":len(d["inventory"]["labels"]),"connectors":len(d["inventory"]["connectors"]),"minor_incidents":sum(x["severity"]=="minor" for x in d["defects"]),"major_incidents":sum(x["severity"]=="major" for x in d["defects"]),"unassigned_incidents":sum(not x["affected_ids"] for x in d["defects"]),"uncertain_findings":sum(bool(x.get("uncertain")) for x in d["defects"]),"inventory_uncertain":d.get("inventory_uncertain"),"clarity_count":len(d.get("clarity_observations",[]))}
                # Deduplicate each affected item at its highest severity within a pass.
                if kind=="broad":
                    affected={}
                    for defect in d["defects"]:
                        for item in defect["affected_ids"]:
                            if affected.get(item)!="major":affected[item]=defect["severity"]
                    reports[f"{kind}{repeat}"]["affected"]={group:{severity:sum(affected.get(x["id"])==severity for x in d["inventory"][group]) for severity in ["minor","major"]} for group in ["labels","connectors"]}
            else:
                receipt=OUT/"jobs"/jid/"receipt.json"
                errors.append({"job":jid,"receipt":json.loads(receipt.read_text()) if receipt.exists() else None})
        broad=[reports[k] for k in ["broad1","broad2"] if k in reports]
        means={k:sum(r[k] for r in broad)/2 for k in ["labels","connectors","minor_incidents","major_incidents"]} if len(broad)==2 else None
        rates=None
        if means:
            rates={group:{s:((sum(r["affected"][group][s] for r in broad)/2)/means[group] if means[group] else None) for s in ["minor","major"]} for group in ["labels","connectors"]}
        drawings[name]={**meta,"reports":reports,"mean_broad_estimates":means,"estimated_affected_rates":rates,"complete":len(reports)==3}
    models={}
    for candidate in MODELS:
        rows=[d for d in drawings.values() if d["candidate"]==candidate]
        models[candidate]={"available_images":len(rows),"complete_images":sum(d["complete"] for d in rows),"skipped_outputs":sum(s["candidate"]==candidate for s in plan["skips"])}
        complete=[d for d in rows if d["complete"]]
        models[candidate]["mean_broad_incidents_per_image"]={s:(sum(d["mean_broad_estimates"][s+"_incidents"] for d in complete)/len(complete) if complete else None) for s in ["minor","major"]}
        models[candidate]["macro_estimated_affected_rates"]={group:{s:(sum(values)/len(values) if values else None) for s in ["minor","major"] for values in [[d["estimated_affected_rates"][group][s] for d in complete if d["estimated_affected_rates"][group][s] is not None]]} for group in ["labels","connectors"]}
    C.save(OUT/"summary.json",{"drawings":drawings,"models":models,"missing_jobs":len(errors),"completed_jobs":sum(len(d["reports"]) for d in drawings.values()),"planned_jobs":len(plan["jobs"]),"errors":errors,"interpretation":"Unvalidated model estimates; focused findings are supplemental, not silently merged. No overall score or weighting."})
    print("Completed",sum(len(d["reports"]) for d in drawings.values()),"/",len(plan["jobs"]),flush=True)

def run():
    plan=json.loads((OUT/"plan.json").read_text());failed=[]
    C.STOP.clear()
    def task(job):
        if C.STOP.is_set():return
        try:
            result=C.one(job)
            if result not in ("ok","skipped","reparsed"):
                failed.append({"id":job["id"],"result":result})
                C.STOP.set()
        except Exception as e:
            result="error: "+str(e);failed.append({"id":job["id"],"result":result});C.STOP.set()
        print(job["id"],result,flush=True)
    try:
        with ThreadPoolExecutor(2) as pool:list(pool.map(task,plan["jobs"]))
    finally:
        C.save(OUT/"run_failures.json",failed);summarize()
    if failed or C.STOP.is_set():raise SystemExit(3)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("command",choices=["prepare","run","summarize"]);a=p.parse_args();C.OUT=OUT
    C.parse=parse_pilot
    C.CALL_TIMEOUT=1000
    C.FAIL_FAST=True
    {"prepare":prepare,"run":run,"summarize":summarize}[a.command]()
