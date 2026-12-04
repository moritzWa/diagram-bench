#!/usr/bin/env python3
"""Four-panel pilot overview from saved scores. No model calls."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "runs/combined_ranking_pilot50_v1/combined_ranking.json").read_text())

TEMPLATE = r'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Diagram benchmark: 50-row pilot overview</title>
<style>*{box-sizing:border-box}body{margin:0;background:#f3f5f7;color:#1c2b3b;font:16px/1.5 system-ui,sans-serif}main{max-width:1500px;margin:auto;padding:28px}h1{font-size:30px;line-height:1.2;margin:0 0 10px}h2{font-size:19px;margin:0 0 4px}p{margin:6px 0 12px}.muted{color:#586b7b;font-size:14px}.status{font-size:13px;font-weight:650;letter-spacing:.04em;color:#21735d}.controls{display:flex;flex-wrap:wrap;gap:16px;align-items:center;margin:16px 0}select,button{font:inherit;padding:7px 10px;background:white;border:1px solid #acbbc8;border-radius:5px;cursor:pointer}.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}.panel{background:white;border:1px solid #d5dde5;border-radius:16px;padding:18px;min-width:0}.panel svg{width:100%;height:auto;display:block}.badge{display:inline-block;font-size:12px;font-weight:700;padding:2px 8px;border-radius:999px;background:#fff1cf;color:#8a5a00;margin-left:8px;vertical-align:middle}.pending{border:2px dashed #b8c4cf;border-radius:12px;padding:30px 22px;color:#44586a;background:#fafbfc;min-height:330px}.notice{border-left:4px solid #b17819;padding:12px 16px;background:#fff5df}.card{background:white;border:1px solid #d5dde5;border-radius:16px;padding:18px;margin:16px 0;overflow-x:auto}table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}th,td{padding:9px 11px;text-align:left;border-bottom:1px solid #e0e6ec;white-space:nowrap}th{font-size:13px;color:#526576}.legend{display:flex;gap:18px;font-size:14px;flex-wrap:wrap;margin:6px 0}.sw{display:inline-block;width:11px;height:11px;border-radius:3px;margin-right:6px}a{color:#235e8b}@media(max-width:1000px){.grid{grid-template-columns:1fr}main{padding:16px}}</style>
<main><div class="status">50-ROW PAPER FIRST · SAVED RESULTS · NO COMBINED-QUALITY CLAIM BEYOND THE DECLARED PROVISIONAL METHOD</div><h1>Three agreed rubrics, one provisional combined ranking</h1>
<p>Facts kept, visual explanation and drawing quality, each scored 0 to 100 on the same tasks. The combined score is the equal-weight mean declared on 30 Nov 2026, before any visual-explanation score existed. Equal weights and the defect severity multiplier are provisional choices, so the sensitivity checks below matter as much as the ranking.</p>
<div class="controls"><label>View <select id="view"></select></label><label><input id="baseline" type="checkbox"> Show published-source baseline</label><span class="muted" id="viewnote"></span></div>
<div class="grid"><section class="panel"><h2>1. Content: facts kept</h2><p class="muted">Fixed source facts retained. Not a scientific-truth check.</p><div id="p-content"></div></section>
<section class="panel"><h2>2. Visual explanation</h2><p class="muted">Agreed communication checks: encoding, connector meaning, hierarchy, grouping, quietness, status, mechanism.</p><div id="p-visual"></div></section>
<section class="panel"><h2>3. Drawing quality</h2><p class="muted">100 minus the share of labels and connectors with a defect, major counted by the selected multiplier.</p><div id="p-drawing"></div></section>
<section class="panel"><h2 id="ctitle">4. Combined</h2><p class="muted" id="csub"></p><div id="p-combined"></div></section></div>
<p class="notice" id="notice"></p>
<div class="card"><h2>What changes the ranking</h2><div id="sens"></div></div>
<div class="card"><h2>Scores, cost and failures</h2><table><thead><tr><th>Model</th><th>Combined rank</th><th>Combined</th><th>Content</th><th>Visual expl.</th><th>Drawing</th><th>API-equiv. $ / image</th><th>Valid / 50</th><th>Refused</th><th>Invalid SVG</th><th>First place, weight grid</th><th>First place, task bootstrap</th></tr></thead><tbody id="table"></tbody></table><p class="muted">Cost is Standard API-equivalent generation cost from recorded tokens, caching disabled, not a subscription invoice. It is not part of the combined score. Refusals and invalid SVGs are not clean drawings; the all-50 view scores them 0.</p></div>
<p class="muted">Limits: one judge family, including its own model family; estimated label and connector inventories; some pilot figures were calibration examples; bootstrap spread covers task sampling only, not judge accuracy. The published source baseline has 100% facts by construction because the fact lists were drawn from it. Links: <a href="../research/scoring/combined-ranking-preregistration-nov30.md">declared method</a> · <a href="../research/scoring/agreed-rubric-status-nov29.md">agreed rubric</a> · <a href="overall_performance.html">content, defects and cost scatter</a> · <a href="../docs/paper-outline.md">paper outline</a></p></main>
<script>
const D=DATA;
const names={'openai__gpt-6.1-sol':'GPT-6.1 Sol','openai__gpt-6.2-astra':'GPT-6.2 Astra','openai__gpt-6.2-sol':'GPT-6.2 Sol','openai__gpt-6-luna':'GPT-6 Luna','anthropic__claude-fable-5-2':'Claude Fable 5.2','anthropic__claude-opus-5-5':'Claude Opus 5.5','anthropic__claude-sonnet-5-5':'Claude Sonnet 5.5','anthropic__claude-haiku-5-5':'Claude Haiku 5.5'};
const dimColor={content:'#3b6fb6',visual:'#2e9b6f',drawing:'#d98a1d'};
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const num=(x,d=1)=>Number.isFinite(x)?x.toFixed(d):'—';
const views={primary:{label:'42 matched successfully rendered tasks, defect multiplier 3',d:D.primary,tasks:D.tasks.matched,baseline:D.baseline_original},
 sensitivity41:{label:'41 tasks, excluding the flagged source figure',d:D.sensitivity.exclude_flagged_source41,tasks:D.sensitivity.exclude_flagged_source41.tasks,baseline:D.sensitivity.exclude_flagged_source41.baseline},
 fail0:{label:'All 50 tasks, refusals and invalid SVGs score 0',d:D.sensitivity.failure_zero_all50,tasks:50,baseline:D.sensitivity.failure_zero_all50.baseline},
 m1:{label:'42 matched tasks, defect multiplier 1',d:D.sensitivity.drawing_multiplier_1,tasks:D.tasks.matched,baseline:D.sensitivity.drawing_multiplier_1.baseline},
 m2:{label:'42 matched tasks, defect multiplier 2',d:D.sensitivity.drawing_multiplier_2,tasks:D.tasks.matched,baseline:D.sensitivity.drawing_multiplier_2.baseline},
 m5:{label:'42 matched tasks, defect multiplier 5',d:D.sensitivity.drawing_multiplier_5,tasks:D.tasks.matched,baseline:D.sensitivity.drawing_multiplier_5.baseline}};
const complete=D.status==='complete',dims=D.dimensions_in_primary;
document.querySelector('#view').innerHTML=Object.entries(views).map(([k,v])=>'<option value="'+k+'">'+esc(v.label)+'</option>').join('');
function bars(id,metric,view,color,showBase){
 const el=document.getElementById(id),rows=D.models.map(m=>({m,v:view.d.means[m][metric]})).filter(r=>Number.isFinite(r.v)).sort((a,b)=>b.v-a.v);
 if(!rows.length){el.innerHTML='<div class="pending"><strong>Not run yet.</strong><p>The agreed visual-explanation checks are being prepared for these 50 tasks. A calibration check against the owner-stated pairs runs first. The shared judge quota resets about 2 Dec 2026, 7:04 PM ET. No score or placeholder number is shown for this rubric until it exists.</p></div>';return;}
 const W=640,rowH=36,L=150,R=70,T=22,H=T+rows.length*rowH+34,pw=W-L-R,sx=x=>L+x/100*pw;
 let s='<svg viewBox="0 0 '+W+' '+H+'" role="img">';
 for(const t of [0,25,50,75,100])s+='<line x1="'+sx(t)+'" y1="'+(T-6)+'" x2="'+sx(t)+'" y2="'+(H-30)+'" stroke="#e1e7ed"/><text x="'+sx(t)+'" y="'+(H-12)+'" text-anchor="middle" font-size="12" fill="#586b7b">'+t+'</text>';
 rows.forEach((r,i)=>{const y=T+i*rowH;s+='<text x="'+(L-10)+'" y="'+(y+19)+'" text-anchor="end" font-size="14">'+esc(names[r.m])+'</text><rect x="'+L+'" y="'+(y+4)+'" width="'+(r.v/100*pw)+'" height="22" rx="3" fill="'+color+'"/><text x="'+(sx(r.v)+7)+'" y="'+(y+20)+'" font-size="13" font-weight="650">'+num(r.v)+'</text>';});
 const b=view.baseline&&view.baseline[metric];
 if(showBase&&Number.isFinite(b)&&metric!=='content')s+='<line x1="'+sx(b)+'" y1="'+(T-6)+'" x2="'+sx(b)+'" y2="'+(H-30)+'" stroke="#444" stroke-dasharray="5 4" stroke-width="2"/><text x="'+(sx(b)-4)+'" y="'+(T-9)+'" text-anchor="end" font-size="12" fill="#444">published source '+num(b)+'</text>';
 el.innerHTML=s+'</svg>';
}
function combined(view,showBase){
 const el=document.getElementById('p-combined'),n=dims.length;
 const rows=D.models.map(m=>({m,v:view.d.combined[m]})).filter(r=>Number.isFinite(r.v)).sort((a,b)=>b.v-a.v);
 const W=640,rowH=36,L=150,R=70,T=22,H=T+rows.length*rowH+34,pw=W-L-R,sx=x=>L+x/100*pw;
 let s='<svg viewBox="0 0 '+W+' '+H+'" role="img">';
 for(const t of [0,25,50,75,100])s+='<line x1="'+sx(t)+'" y1="'+(T-6)+'" x2="'+sx(t)+'" y2="'+(H-30)+'" stroke="#e1e7ed"/><text x="'+sx(t)+'" y="'+(H-12)+'" text-anchor="middle" font-size="12" fill="#586b7b">'+t+'</text>';
 rows.forEach((r,i)=>{const y=T+i*rowH;let x=L;s+='<text x="'+(L-10)+'" y="'+(y+19)+'" text-anchor="end" font-size="14">'+(complete?(i+1)+'. ':'')+esc(names[r.m])+'</text>';
  for(const d of dims){const w=view.d.means[r.m][d]/n/100*pw;s+='<rect x="'+x+'" y="'+(y+4)+'" width="'+w+'" height="22" fill="'+dimColor[d]+'" opacity="'+(complete?1:.55)+'"><title>'+esc(d+': '+num(view.d.means[r.m][d])+' ÷ '+n)+'</title></rect>';x+=w;}
  s+='<text x="'+(x+7)+'" y="'+(y+20)+'" font-size="13" font-weight="650">'+num(r.v)+'</text>';});
 const b=view.baseline;
 if(showBase&&b&&dims.every(d=>Number.isFinite(b[d]))){const v=dims.reduce((a,d)=>a+b[d],0)/n;s+='<line x1="'+sx(v)+'" y1="'+(T-6)+'" x2="'+sx(v)+'" y2="'+(H-30)+'" stroke="#444" stroke-dasharray="5 4" stroke-width="2"/><text x="'+(sx(v)-4)+'" y="'+(T-9)+'" text-anchor="end" font-size="12" fill="#444">published source '+num(v)+'</text>';}
 el.innerHTML='<div class="legend">'+dims.map(d=>'<span><i class="sw" style="background:'+dimColor[d]+'"></i>'+(d==='content'?'Content':d==='visual'?'Visual explanation':'Drawing quality')+' ÷ '+n+'</span>').join('')+'</div>'+s+'</svg>';
}
function render(){
 const key=document.querySelector('#view').value,view=views[key],showBase=document.querySelector('#baseline').checked;
 document.querySelector('#viewnote').textContent=view.tasks+' tasks';
 bars('p-content','content',view,dimColor.content,showBase);bars('p-visual','visual',view,dimColor.visual,showBase);bars('p-drawing','drawing',view,dimColor.drawing,showBase);combined(view,showBase);
 document.querySelector('#ctitle').innerHTML='4. Combined'+(complete?'':'<span class="badge">PREVIEW: 2 of 3 rubrics</span>');
 document.querySelector('#csub').textContent=complete?'Equal-weight mean of the three rubric scores. Stacked segments show each rubric’s contribution.':'Visual explanation has not been scored, so this preview averages content and drawing quality only. It is not the declared three-rubric ranking.';
 document.querySelector('#notice').textContent=complete?'This combined ranking is provisional. Check the sensitivity list before naming a leader.':'The declared combined ranking waits for visual-explanation scores. This preview is shown so the chart structure and the effect of failures and weights can be inspected, not as a finding.';
 const grid=D.sensitivity.weight_grid.models,boot=D.sensitivity.bootstrap_tasks,rk=view.d.rank;
 const order=D.models.slice().sort((a,b)=>(rk[a]??99)-(rk[b]??99));
 document.querySelector('#table').innerHTML=order.map(m=>{const v=D.output_validity[m],c=D.api_equivalent_generation_cost_usd_per_image[m],means=view.d.means[m];return '<tr><td>'+esc(names[m])+'</td><td>'+(rk[m]??'—')+'</td><td>'+num(view.d.combined[m])+'</td><td>'+num(means.content)+'</td><td>'+(means.visual===undefined?'not run':num(means.visual))+'</td><td>'+num(means.drawing)+'</td><td>$'+c.toFixed(c<.01?4:3)+'</td><td>'+v.valid_render_n+'</td><td>'+v.refusals+'</td><td>'+v.invalid_svgs+'</td><td>'+Math.round(100*grid[m].first_share)+'% (rank '+grid[m].rank_min+'–'+grid[m].rank_max+')</td><td>'+Math.round(100*boot[m].first_share)+'%</td></tr>'}).join('');
 const winner=o=>{const r=Object.entries(o.rank).find(([k,v])=>v===1);return r?names[r[0]]:'—'};
 const S=D.sensitivity,rows=[['Primary (this view)',winner(view.d)],['41 tasks, flagged source removed',winner(S.exclude_flagged_source41)],['All 50 tasks, failures score 0',winner(S.failure_zero_all50)],['Defect multiplier 1',winner(S.drawing_multiplier_1)],['Defect multiplier 2',winner(S.drawing_multiplier_2)],['Defect multiplier 5',winner(S.drawing_multiplier_5)],['Geometric mean',winner(S.geometric_mean)],['Mean of per-rubric ranks',winner(S.mean_of_dimension_ranks)]];
 document.querySelector('#sens').innerHTML='<p class="muted">First place under each declared check'+(complete?'':' (preview with 2 rubrics)')+':</p><table><tbody>'+rows.map(r=>'<tr><td>'+esc(r[0])+'</td><td><strong>'+esc(r[1])+'</strong></td></tr>').join('')+'</tbody></table><p class="muted">Weight grid: '+S.weight_grid.combinations+' weight combinations in steps of 0.1. Bootstrap: 2,000 resamples of tasks, seed 20261130.</p>';
}
document.querySelector('#view').onchange=render;document.querySelector('#baseline').onchange=render;render();
</script></html>'''

def main():
    page = TEMPLATE.replace("const D=DATA;", "const D=" + json.dumps(DATA).replace("</", "<\\/") + ";")
    target = ROOT / "viewer/overview.html"
    target.write_text(page)
    print(target)


if __name__ == "__main__":
    main()
