#!/usr/bin/env python3
"""Two held-out drawings, two independent whole-image passes each. No prompt tuning.
Uses the frozen targeted calibration prompt and subscription runner.
"""
import argparse
import json
import shutil
import time
from pathlib import Path
from PIL import Image
import defect_calibration as C

ROOT = C.ROOT
OUT = ROOT / "runs/defect_holdout_v1"
CASES = [("case01", "arxiv-2611.14043-f1"), ("case02", "arxiv-2609.03843-f3")]

def prepare():
    if (OUT/"plan.json").exists():
        print("Frozen held-out plan exists; unchanged");return
    frozen={f["id"]:f for f in json.loads((ROOT/"browser/frozen_selection.json").read_text())["figures"]}
    prompt=(ROOT/"runs/defect_calibration_v1/jobs/roadmap__openai__gpt-6.2-astra__specific/prompt.txt").read_text()
    jobs=[];meta={}
    for name,fid in CASES:
        source=ROOT/"runs/bench_v1/openai__gpt-6.1-sol"/fid/"redraw.png"
        image=OUT/"inputs"/name/"image.png"
        image.parent.mkdir(parents=True,exist_ok=True);shutil.copy(source,image)
        with Image.open(image) as im:size=list(im.size)
        meta[name]={"figure_id":fid,"title":frozen[fid]["title"],"source_image":str(source.relative_to(ROOT)),"image_sha256":C.sha(image),"size":size}
        for repeat in (1,2):
            jid=f"{name}__openai__gpt-6.2-astra__pass{repeat}"
            folder=OUT/"jobs"/jid;folder.mkdir(parents=True,exist_ok=True)
            (folder/"prompt.txt").write_text(prompt)
            jobs.append({"id":jid,"diagram":name,"provider":"openai","model":"gpt-6.2-astra","condition":"specific","part":None,"repeat":repeat,"effort":"high","images":[str(image.resolve())],"image_sha256":[C.sha(image)],"prompt_sha256":C.sha(folder/"prompt.txt")})
    C.save(OUT/"plan.json",{"scope":"Two cases held out from the two-diagram calibration, not unseen throughout the project. Selected before inspecting these new judge outputs. Human review pending.","no_crops":True,"prompt_source":"Frozen calibration specific prompt; byte identical","jobs":jobs,"inputs":meta,"call_count":4,"created_at":time.time()})
    print("Frozen 4 held-out calls",flush=True)

def review(page_path=None, fresh=False, conditions=None, one_at_time=False):
    plan=json.loads((OUT/"plan.json").read_text());cases=[]
    for name,meta in plan["inputs"].items():
        reports=[];supplemental=[]
        for job in plan["jobs"]:
            if job["diagram"]!=name:continue
            if conditions and job.get("condition") not in conditions and job.get("condition")!="focused":continue
            p=OUT/"jobs"/job["id"]/"report.json"
            if not p.exists():continue
            d=json.loads(p.read_text());d["pass"]=job["repeat"]
            if conditions and job.get("condition")=="focused":
                d["pass"]="Focused arrows";supplemental.append(d);continue
            affected={}
            for defect in d["defects"]:
                for i in defect["affected_ids"]:
                    if affected.get(i)!="major":affected[i]=defect["severity"]
            d["counts"]={"minor":sum(x["severity"]=="minor" for x in d["defects"]),"major":sum(x["severity"]=="major" for x in d["defects"]),"labels":len(d["inventory"]["labels"]),"connectors":len(d["inventory"]["connectors"]),"affected_labels":sum(x["id"] in affected for x in d["inventory"]["labels"]),"affected_connectors":sum(x["id"] in affected for x in d["inventory"]["connectors"])}
            reports.append(d)
        cases.append({"name":name,**meta,"image":"../"+str(OUT.relative_to(ROOT))+"/inputs/"+name+"/image.png","reports":reports,"supplemental_reports":supplemental})
    C.save(OUT/"review_data.json",cases)
    html=r'''<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Drawing defects · two held-out cases</title>
<style>*{box-sizing:border-box}body{margin:0;background:#f2f4f7;color:#223044;font:15px/1.5 system-ui}header{background:white;padding:24px;border-bottom:1px solid #ccd4df}h1{margin:0}main{padding:24px}.case{margin-bottom:70px}.layout{display:grid;grid-template-columns:minmax(600px,2fr) minmax(380px,1fr);gap:20px;align-items:start}.imagearea{position:sticky;top:12px;background:white;border:1px solid #ccd4df;padding:8px;border-radius:12px}.canvas{position:relative}.canvas img{display:block;width:100%;border-radius:3px}.box{position:absolute;pointer-events:none;border:3px solid #d03632;background:#ff453a20;display:none}.box.active{display:block}.panel{background:white;padding:16px;border:1px solid #ccd4df;border-radius:12px}button,select{font:inherit;padding:6px;cursor:pointer}button{margin:2px}.muted{color:#657083}.defect{border-top:1px solid #dde2ea;padding:12px 0}.major{color:#a02626}.minor{color:#966000}table{border-collapse:collapse;width:100%;margin:12px 0}th,td{text-align:left;border-bottom:1px solid #dde2ea;padding:6px}details{margin:12px 0}.notice{padding:10px;background:#fff3d9}a{color:#225b90}@media(max-width:1100px){.layout{display:block}.imagearea{position:relative}.panel{margin-top:12px}}</style>
<header><h1>Two held-out drawings: inspect the defects</h1><p>GPT-6.2 Astra, high effort. Whole image only. Two isolated calls per drawing, using the frozen calibration prompt.</p><p class="notice">These are proposed defects, not verified facts. Use “Locate” to see the reported region. Both passes are shown; no favorable pass was selected. Counts are model estimates. No penalty weights or combined score.</p><p>Optional review choices are saved in this browser only. “Download my review” exports them; it does not send anything.</p><button id="export">Download my review</button></header><main id="root"></main>
<script>const cases=DATA;const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));const storage='diagram-defect-holdout-v1';let answers={};try{answers=JSON.parse(localStorage.getItem(storage)||'{}')}catch{}
function render(){document.querySelector('#root').innerHTML=cases.map((c,index)=>{let labels=c.reports.length?c.reports.reduce((s,r)=>s+r.counts.labels,0)/c.reports.length:null;let connectors=c.reports.length?c.reports.reduce((s,r)=>s+r.counts.connectors,0)/c.reports.length:null;return `<section class="case" id="${c.name}"><h2>${index+1}. ${esc(c.title)}</h2><p class="muted">${esc(c.figure_id)} · shown drawing: GPT-6.1 Sol · held out from calibration, not from all earlier project work.</p><table><tr><th>Judge pass</th><th>Label blocks</th><th>Connectors</th><th>Minor incidents</th><th>Major incidents</th></tr>${c.reports.map(r=>`<tr><td>${r.pass}</td><td>${r.counts.labels}</td><td>${r.counts.connectors}</td><td>${r.counts.minor}</td><td>${r.counts.major}</td></tr>`).join('')}</table><p>Mean inventory estimate: <strong>${labels??'pending'} labels; ${connectors??'pending'} connectors</strong>. Inventory uncertainty: ${c.reports.map(r=>'pass '+r.pass+' '+(r.inventory_uncertain?'flagged':'not flagged')).join('; ')}.</p><div class="layout"><div class="imagearea"><a href="${esc(c.image)}" target="_blank">Open full-size image</a><div class="canvas"><img src="${esc(c.image)}" alt="${esc(c.title)}"><div class="box" id="box-${c.name}"></div></div><button data-clear="${c.name}">Clear highlight</button></div><div class="panel">${c.reports.map(r=>`<details ${r.pass===1?'open':''}><summary>Pass ${r.pass}: ${r.defects.length} proposed incidents</summary><p class="muted">${esc(r.inventory_note)}</p>${r.defects.map((d,i)=>{const key=c.name+'/'+r.pass+'/'+d.id;return `<div class="defect"><strong class="${d.severity}">${esc(d.id)} · ${esc(d.severity)} · ${esc(d.kind)}</strong>${d.uncertain?' (uncertain)':''}<p>${esc(d.location)}</p><p>${esc(d.evidence)}</p><button data-case="${c.name}" data-pass="${r.pass}" data-index="${i}">Locate</button><label>Your view <select data-review="${key}">${['Not reviewed','Agree: minor','Agree: major','Not an error','Unsure'].map(v=>`<option ${answers[key]===v?'selected':''}>${v}</option>`).join('')}</select></label></div>`}).join('')}<details><summary>Inventory behind this count</summary><h4>Labels</h4><ol>${r.inventory.labels.map(l=>`<li>${esc(l.id)}: ${esc(l.text)}</li>`).join('')}</ol><h4>Connectors</h4><ol>${r.inventory.connectors.map(l=>`<li>${esc(l.id)}: ${esc(l.source)} → ${esc(l.target)}</li>`).join('')}</ol></details></details>`).join('')}</div></div></section>`}).join('')}
document.onclick=e=>{const b=e.target.closest('button');if(!b)return;if(b.dataset.clear){document.getElementById('box-'+b.dataset.clear).classList.remove('active');return}if(b.dataset.case){const c=cases.find(c=>c.name===b.dataset.case),r=c.reports.find(r=>r.pass==b.dataset.pass),d=r.defects[+b.dataset.index],box=document.getElementById('box-'+c.name),[l,t,rr,bb]=d.bbox;Object.assign(box.style,{left:l/10+'%',top:t/10+'%',width:(rr-l)/10+'%',height:(bb-t)/10+'%'});box.classList.add('active')}};document.onchange=e=>{if(e.target.dataset.review){answers[e.target.dataset.review]=e.target.value;try{localStorage.setItem(storage,JSON.stringify(answers))}catch{}}};document.getElementById('export').onclick=()=>{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify({protocol:storage,answers},null,2)],{type:'application/json'}));a.download='drawing-defect-review.json';a.click();URL.revokeObjectURL(a.href)};render();</script>'''
    if fresh:
        html=html.replace("Two held-out drawings: inspect the defects", "Two fresh drawings: revised checks")
        html=html.replace("using the frozen calibration prompt.", "using the byte-identical revised clearance and arrow-construction prompt. No crops or annotations.")
        html=html.replace("held out from calibration, not from all earlier project work.", "randomly selected outside the 50-figure inspection sample and earlier visual-evaluation rows before these results were seen.")
        html=html.replace("diagram-defect-holdout-v1", "diagram-defect-fresh-v1")
    page=Path(page_path) if page_path else ROOT/"viewer/defect_holdout.html"
    if one_at_time:
        html=html.replace(';render();</script>', ';window.pilotAllCases=cases.slice();cases.splice(1);render();</script>')
    html += '<link rel="stylesheet" href="defect_overlays.css"><script src="defect_overlays.js"></script>'
    page.write_text(html.replace("DATA;",json.dumps(cases,ensure_ascii=False).replace("</",r"<\/")+";"))
    print(page,flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("command",choices=["prepare","run","review"]);a=parser.parse_args()
    C.OUT=OUT
    if a.command=="prepare":prepare()
    elif a.command=="review":review()
    else:C.run();review()
