#!/usr/bin/env python3
"""36-call image-only calibration. No full-cohort run. Subscription only.
prepare freezes inputs/gold/prompts, run resumes missing jobs, summarize lists reports.
"""
import argparse
import hashlib
import json
import os
import signal
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
import bench_run as B

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "runs/defect_calibration_v1"
MODELS = [("openai", "gpt-6-astra"), ("openai", "gpt-6.2-astra"), ("anthropic", "claude-opus-5-5")]
IMAGES = {"roadmap": "runs/bench_v1/openai__gpt-6-luna/arxiv-2607.09805-f2/redraw.png", "baff": "runs/bench_v1/openai__gpt-6.1-sol/pmc-PMC13752573-f1/redraw.png"}
STOP = threading.Event()
QUOTA_LOCK = threading.Lock()
CHECKED = {}
CALL_TIMEOUT = 1000
FAIL_FAST = False
SCHEMA = """Return strict JSON only:
{"inventory":{"labels":[{"id":"L1","text":"...","bbox":[0,0,100,100]}],
"connectors":[{"id":"C1","source":"...","target":"...","bbox":[0,0,100,100]}]},
"inventory_uncertain":false,"inventory_note":"...",
"defects":[{"id":"D1","kind":"...","severity":"minor","affected_ids":["L1"],
"bbox":[0,0,100,100],"location":"...","evidence":"...","uncertain":false}]}
All bboxes are [left,top,right,bottom] in 0..1000 coordinates of the PRIMARY inspected image,
not the overview. Give the smallest region that identifies the incident.
List each independent defect separately. Empty lists are allowed; no minimum error quota.
Do not count the same incident twice. Distinct defective target branches count separately.
No holistic score or partly rating.
"""
COMMON = """You inspect rendered scientific/technical diagram pixels only.
No source code, published reference, model identity or marked defects are provided.
Inventory the PRIMARY image, then list drawing defects with local visible evidence.
One label is ONE functionally unified spatial text block: a component name, paragraph,
wrapped annotation, heading or bullet entry. Wrapped lines are ONE label.
A visibly separate title and description are TWO blocks; newlines alone do not split blocks.
Equation scripts stay with the equation. Container borders are not labels.
One connector is one source-to-target branch, regardless of bends/segments.
A shared trunk feeding three targets is THREE connectors, not four.
A single double-headed route is ONE connector; two distinct routes are two.
Arrow characters inside prose are not connectors. Cropped stubs are not new global branches.
If grouping/counting/endpoints are uncertain, flag that rather than inventing a precise inventory.
Minor defect: visible flaw, but the affected label/relationship remains clearly interpretable.
Major defect: text is obscured/unreadable, or a relationship becomes ambiguous/disconnected/
misleading because of rendering. Do not count factual omissions or aesthetic preferences.
Boxes/arrows can be ideal. Intentional nesting, clear line crossings and arrowheads touching
target borders are not automatically errors. Do not infer an error just from proximity.
"""
SPECIFIC = """Inspect each area separately for these defect classes:
1 TEXT: overlapping text, text crossing a line/border/arrowhead, low readability.
2 CLIPPING/SPILL: labels, arrows or other elements unintentionally cut off or spilling beyond
their intended enclosing group. Check annotations near the bottom and group boundaries.
3 CONNECTORS: visibly detached/cut-off arrowheads, unclear endpoints, overlapping heads,
lines hidden behind unrelated objects and ambiguous junctions. Trace long paths using context.
Each finding must identify actual interfering marks or the exact ambiguity, not generic criticism.
"""

def save(p, d):
    p.parent.mkdir(parents=True, exist_ok=True)
    temp = p.with_name(p.name + ".tmp")
    temp.write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n")
    temp.replace(p)

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def prepare():
    planpath = OUT / "plan.json"
    if planpath.exists():
        print("Frozen plan already exists; unchanged")
        return
    jobs, manifest = [], {}
    for name, rel in IMAGES.items():
        src = ROOT / rel
        dest = OUT / "inputs" / name
        dest.mkdir(parents=True, exist_ok=True)
        with Image.open(src) as im:
            w,h = im.size
            im.save(dest / "image.png")
            overview = im.copy(); overview.thumbnail((700,700)); overview.save(dest / "overview.png")
            boxes = [(0,0,int(w*.6),int(h*.6)), (int(w*.4),0,w,int(h*.6)), (0,int(h*.4),int(w*.6),h), (int(w*.4),int(h*.4),w,h)]
            for k,box in enumerate(boxes): im.crop(box).save(dest / f"part{k}.png")
        manifest[name] = {"source":rel,"source_sha256":sha(src),"size":[w,h],"crop_boxes":boxes}
        for provider,model in MODELS:
            for cond,part in [("generic",None),("specific",None)] + [("crops",i) for i in range(4)]:
                images = [dest / "image.png"] if part is None else [dest / f"part{part}.png", dest / "overview.png"]
                prompt = COMMON + ("Inspect visible drawing defects in the whole diagram.\n" if cond == "generic" else SPECIFIC)
                if part is not None:
                    prompt += "The FIRST image is the PRIMARY crop. The SECOND is only a full-image overview. Count only primary-crop items. A crop boundary is NOT a diagram boundary: cut stubs at the crop edge are not defects. Use the overview to confirm boundary claims; if it is insufficient set uncertain=true.\n"
                prompt += SCHEMA
                jobid = f"{name}__{provider}__{model}__{cond}" + (f"_{part}" if part is not None else "")
                folder = OUT / "jobs" / jobid
                folder.mkdir(parents=True, exist_ok=True)
                (folder / "prompt.txt").write_text(prompt)
                jobs.append({"id":jobid,"diagram":name,"provider":provider,"model":model,"condition":cond,"part":part,"effort":"high","images":[str(p.resolve()) for p in images],"image_sha256":[sha(p) for p in images],"prompt_sha256":sha(folder/"prompt.txt")})
    # Gold is evaluator-side only. Never passed in prompts or attachments.
    gold = {"provenance":"User-marked roadmap locations plus assistant pixel audit. Partial annotations, not exhaustive human ground truth.","units":"bbox in original pixels", "roadmap":{
      "confirmed":[
       {"id":"R1","kind":"text_border_overlap","bbox":[680,847,790,885],"description":"same phase label intersects the anchor/positive box outlines","provenance":"user circle; assistant confirmed"},
       {"id":"R2","kind":"overlapping_arrowheads","bbox":[1355,752,1395,797],"description":"gray and blue incoming arrowheads overlap beside R-peak output","provenance":"user circle; assistant confirmed"},
       {"id":"R3","kind":"text_spill","bbox":[565,932,1255,965],"description":"ECG dataset supplies ... annotation is below white supervision container bottom","provenance":"user rectangle; assistant confirmed"}],
      "disputed":[
       {"id":"R4","bbox":[772,646,810,686],"description":"green incoming CNN arrowhead near target border; contact versus unintended gap must be resolved"},
       {"id":"R5","bbox":[1264,640,1305,676],"description":"blue incoming embeddings arrowhead near target border; contact versus unintended gap must be resolved"}],
      "clean_controls":[
       {"id":"RC1","bbox":[72,138,435,267],"description":"pretraining dataset text block remains readable in its container"},
       {"id":"RC2","bbox":[435,188,536,217],"description":"pretraining dataset-to-transformer arrow joins target clearly"},
       {"id":"RC3","bbox":[1390,656,1542,728],"description":"phase match box title and loss text fit"}]},
      "baff":{
      "confirmed":[
       {"id":"B1","kind":"connector_text_overlap","bbox":[330,495,365,530],"description":"vertical BAFF-R incoming connector passes through receptor-associated-signaling heading","provenance":"assistant pixel audit"},
       {"id":"B2","kind":"connector_text_overlap","bbox":[1102,1115,1140,1150],"description":"BCMA-to-output vertical connector crosses gamma-secretase cleavage text","provenance":"assistant pixel audit"},
       {"id":"B3","kind":"connector_text_overlap","bbox":[675,1028,710,1060],"description":"TACI-to-output connector crosses evidence footnote text","provenance":"assistant pixel audit"}],
      "disputed":[],
      "clean_controls":[
       {"id":"BC1","bbox":[56,28,1260,111],"description":"main title and subtitle are readable"},
       {"id":"BC2","bbox":[1075,183,1508,378],"description":"membrane BAFF ligand/source card has clear text"},
       {"id":"BC3","bbox":[1190,1400,1506,1606],"description":"autoimmune outcome labels fit their card"}]}}
    save(OUT / "gold.json", gold)
    save(planpath,{"scope":"Two calibration diagrams only; NOT the stopped 50-figure batch", "jobs":jobs,"inputs":manifest,"call_count":len(jobs),"effort":"high","created_at":time.time()})
    print("Frozen",len(jobs),"calls",flush=True)

def quota(provider):
    with QUOTA_LOCK:
        if time.time()-CHECKED.get(provider,0)<300:return
        if provider == "openai":
            p=subprocess.run([sys.executable,str(ROOT/"subscription_test/usage_snapshot.py")],capture_output=True,text=True,timeout=60)
            if p.returncode:raise RuntimeError("cannot verify ChatGPT quota")
            d=json.loads(p.stdout);limits=d.get("rate_limit") or {}
            if not limits.get("allowed") or limits.get("limit_reached") or any(w and w.get("used_percent",100)>=85 for w in [limits.get("primary_window"),limits.get("secondary_window")]):raise RuntimeError("ChatGPT quota unavailable or >=85%")
        else:
            for attempt in range(4):
                p=subprocess.run(["bun",str(ROOT/"subscription_test/claude_usage_snapshot.ts")],capture_output=True,text=True,timeout=110)
                d=json.loads(p.stdout) if p.returncode==0 else {}
                accounts=d.get("accounts",[])
                if any(a.get("status")==200 and isinstance(a.get("seven_day"),dict) for a in accounts):break
                time.sleep(60)
            ready=any(a.get("status")==200 and isinstance(a.get("seven_day"),dict) and all(w is None or isinstance(w,dict) and w.get("utilization",100)<85 for w in [a.get("seven_day"),a.get("five_hour"),a.get("seven_day_sonnet")]) for a in accounts)
            if not ready:raise RuntimeError("Claude quota unavailable or >=85%")
        with (OUT/"quota.jsonl").open("a") as h:h.write(json.dumps({"at":time.time(),"provider":provider,"snapshot":d})+"\n")
        CHECKED[provider]=time.time()

def parse(text):
    start,end=text.find("{"),text.rfind("}")
    d=json.loads(text[start:end+1])
    assert isinstance(d.get("defects"),list) and isinstance(d.get("inventory"),dict)
    ids=set()
    for group in ["labels","connectors"]:
        assert isinstance(d["inventory"].get(group),list)
        for item in d["inventory"][group]:
            assert item["id"] not in ids
            ids.add(item["id"])
    for item in d["defects"]:
        assert item["severity"] in ["minor","major"] and item.get("evidence")
        assert item.get("affected_ids") and set(item["affected_ids"])<=ids
        b=item["bbox"];assert len(b)==4 and all(isinstance(x,(float,int)) and 0<=x<=1000 for x in b) and b[0]<=b[2] and b[1]<=b[3]
    return d

def one(job):
    if STOP.is_set():return "stopped"
    folder=OUT/"jobs"/job["id"]
    if (folder/"report.json").exists():return "skipped"
    assert sha(folder/"prompt.txt")==job["prompt_sha256"]
    assert [sha(Path(p)) for p in job["images"]]==job["image_sha256"]
    if (folder/"reply.txt").exists():
        try:
            save(folder/"report.json",parse((folder/"reply.txt").read_text()));return "reparsed"
        except Exception:return "invalid_saved_json"
    quota(job["provider"])
    receipt={"status":"started","job":job,"at":time.time(),"paid_api_charge_usd":0}
    save(folder/"receipt.json",receipt)
    cmd=[sys.executable,str(ROOT/"subscription_test/run_opencode_model.py"),"--provider",job["provider"],"--model",job["model"],"--effort",job["effort"],"--prompt-file",str(folder/"prompt.txt"),"--out",str(folder/"reply.txt"),"--timeout",str(CALL_TIMEOUT)]
    for image in job["images"]:cmd.extend(["--image",image])
    if FAIL_FAST:cmd.append("--fail-fast")
    # A bounded fresh wrapper; never paid-API fallback. Owned process group dies on timeout.
    proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,start_new_session=True)
    try:stdout,stderr=proc.communicate(timeout=CALL_TIMEOUT+120)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid,signal.SIGTERM)
        try:stdout,stderr=proc.communicate(timeout=15)
        except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);stdout,stderr=proc.communicate()
        receipt.update(status="error",error="timeout");save(folder/"receipt.json",receipt);return "timeout"
    (folder/"transport.stderr.txt").write_text(stderr)
    usage=json.loads((folder/"reply.usage.json").read_text()) if (folder/"reply.usage.json").exists() else {}
    receipt.update(usage=usage,exit_code=proc.returncode,finished_at=time.time())
    answering_models=usage.get("assistant_models") or []
    if proc.returncode or not answering_models or any(m != job["provider"]+"/"+job["model"] for m in answering_models):
        receipt.update(status="error",error=usage.get("error",stderr[-300:]));save(folder/"receipt.json",receipt)
        if proc.returncode==3:STOP.set()
        return "transport_error"
    try:
        report=parse((folder/"reply.txt").read_text());save(folder/"report.json",report)
    except Exception as e:
        receipt.update(status="invalid_json",error=str(e));save(folder/"receipt.json",receipt);return "invalid_json"
    receipt["status"]="ok";save(folder/"receipt.json",receipt);return "ok"

def run():
    plan=json.loads((OUT/"plan.json").read_text())
    def task(j):
        try:r=one(j)
        except Exception as e:r="error: "+str(e);STOP.set()
        print(j["id"],r,flush=True)
    with ThreadPoolExecutor(2) as pool:list(pool.map(task,plan["jobs"]))
    summarize()
    if STOP.is_set():raise SystemExit(3)

def summarize():
    plan=json.loads((OUT/"plan.json").read_text());rows=[]
    for j in plan["jobs"]:
        p=OUT/"jobs"/j["id"]/"report.json"
        if not p.exists():rows.append({"id":j["id"],"status":"missing"});continue
        d=json.loads(p.read_text());rows.append({"id":j["id"],"status":"ok","labels":len(d["inventory"]["labels"]),"connectors":len(d["inventory"]["connectors"]),"minor":sum(x["severity"]=="minor" for x in d["defects"]),"major":sum(x["severity"]=="major" for x in d["defects"]),"uncertain":d.get("inventory_uncertain")})
    save(OUT/"execution_summary.json",rows)
    print("reports",sum(r["status"]=="ok" for r in rows),"of",len(rows),flush=True)

if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("command",choices=["prepare","run","summarize"]);args=a.parse_args()
    {"prepare":prepare,"run":run,"summarize":summarize}[args.command]()
