#!/usr/bin/env python3
"""Offline pilot review, one drawing at a time to keep the page responsive."""
import json
import defect_holdout as H
from defect_pilot50 import ROOT,OUT

if __name__=="__main__":
    H.OUT=OUT
    page=ROOT/"viewer/defect_pilot50.html"
    H.review(page,fresh=True,conditions={"broad"},one_at_time=True)
    text=page.read_text()
    text=text.replace('Two fresh drawings: revised checks','50-figure defect pilot')
    text=text.replace('two held-out cases','50-figure pilot')
    text=text.replace('randomly selected outside the 50-figure inspection sample and earlier visual-evaluation rows before these results were seen.','fixed 50-figure inspection sample; two broad estimates plus a separate focused arrow check.')
    text=text.replace('diagram-defect-fresh-v1','diagram-defect-pilot50-v1')
    text=text.replace('using the byte-identical revised clearance and arrow-construction prompt. No crops or annotations.','using the frozen latest broad prompt, plus a focused arrowhead audit. No crops or annotations.')
    plan=json.loads((OUT/'plan.json').read_text())
    summary=json.loads((OUT/'summary.json').read_text())
    render_audit=json.loads((OUT/'render_audit.json').read_text()) if (OUT/'render_audit.json').exists() else {'invalid_outputs':[]}
    audit=json.loads((OUT/'common_row_summary.json').read_text()) if (OUT/'common_row_summary.json').exists() else {}
    source_flags=json.loads((ROOT/'browser/data/source_curation_flags.json').read_text()) if (ROOT/'browser/data/source_curation_flags.json').exists() else {}
    text += '<script>window.pilotMetadata='+json.dumps({'models':plan['models'],'skips':plan['skips'],'completed':summary['completed_jobs'],'planned':summary['planned_jobs'],'invalid_outputs':render_audit['invalid_outputs'],'comparison':audit.get('successful_render_common_rows'),'source_flags':source_flags})+';</script>'
    text += r'''<script>
const allPilot=window.pilotAllCases;
const pilotMeta=window.pilotMetadata;
const purpose=document.createElement('p');purpose.className='notice';purpose.textContent='Each figure is one paper-derived task. The Drawing selector switches between eight AI redraws and the published source figure used as a baseline. Published source does not mean verified human-made. The page defaults to an AI redraw. Review is an optional spot-check of judge mistakes, not a request to annotate all 50 rows.';document.querySelector('header').append(purpose);
const names={'original':'Published original','openai__gpt-6.1-sol':'GPT-6.1 Sol','openai__gpt-6.2-astra':'GPT-6.2 Astra','openai__gpt-6.2-sol':'GPT-6.2 Sol','openai__gpt-6-luna':'GPT-6 Luna','anthropic__claude-fable-5-2':'Claude Fable 5.2','anthropic__claude-opus-5-5':'Claude Opus 5.5','anthropic__claude-sonnet-5-5':'Claude Sonnet 5.5','anthropic__claude-haiku-5-5':'Claude Haiku 5.5'};
const completion=document.createElement('p');completion.textContent=pilotMeta.completed+' / '+pilotMeta.planned+' checks saved across 440 submitted images. Ten refusals and '+pilotMeta.invalid_outputs.length+' invalid SVG outputs are reported separately. This is the 50-row pilot, not the full cohort.';document.querySelector('header').append(completion);
if(pilotMeta.comparison){
 const comparison=document.createElement('details');
 comparison.innerHTML='<summary>Same-row defect estimates ('+pilotMeta.comparison.figure_count+' successfully rendered rows)</summary><p>Rendering defects only, not overall quality or content retention. Mean incidents across two broad passes. Focused findings are not added. Refusals and invalid SVGs are separate output-validity failures; this table is conditional on successful rendering.</p><table><tr><th>Drawing source</th><th>Minor / image</th><th>Major / image</th></tr>'+Object.entries(pilotMeta.comparison.models).map(([model,r])=>'<tr><td>'+esc(names[model]||model)+'</td><td>'+r.mean_broad_incidents_per_image.minor.toFixed(2)+'</td><td>'+r.mean_broad_incidents_per_image.major.toFixed(2)+'</td></tr>').join('')+'</table><p>Both inventories, estimated denominators and uncertainty flags are shown per drawing below. Counts remain model estimates. Published originals are a baseline, not perfect-quality gold.</p>';
 document.querySelector('header').append(comparison);
}
const pilotNav=document.createElement('div');pilotNav.className='overlay-toolbar';
pilotNav.innerHTML='<label>Figure <select id="pilotFigure"></select></label><label>Drawing <select id="pilotModel"></select></label><span id="pilotProgress"></span>';
document.querySelector('header').append(pilotNav);
const figureSelect=document.querySelector('#pilotFigure'),modelSelect=document.querySelector('#pilotModel');
const figureIds=[...new Set(allPilot.map(c=>c.figure_id))];
figureSelect.innerHTML=figureIds.map((id,i)=>'<option value="'+esc(id)+'">'+(i+1)+'. '+esc(allPilot.find(c=>c.figure_id===id).title)+'</option>').join('');
let priorModel='openai__gpt-6.1-sol';
function updatePilotModels(){
 const choices=allPilot.filter(c=>c.figure_id===figureSelect.value);
 modelSelect.innerHTML=pilotMeta.models.map(model=>{const c=choices.find(c=>c.candidate===model);const invalid=c&&pilotMeta.invalid_outputs.find(r=>r.drawing===c.name);const skip=pilotMeta.skips.find(s=>s.figure_id===figureSelect.value&&s.candidate===model);return '<option '+(!c?'disabled ':'')+'value="'+esc(c?c.name:model)+'">'+(model==='original'?'SOURCE FROM PAPER · ':'AI REDRAW · ')+esc(names[model]||model)+(invalid?' (invalid SVG)':c?'':' ('+esc(skip?.reason||'unavailable')+')')+'</option>'}).join('');
 const preferred=choices.find(c=>c.candidate===priorModel);if(preferred)modelSelect.value=preferred.name;
 updatePilotDrawing();
}
function updatePilotDrawing(){
 const c=allPilot.find(c=>c.name===modelSelect.value);if(!c)return;priorModel=c.candidate;
 cases.splice(0,cases.length,c);render();window.initDefectOverlays();
 const complete=c.reports.length===2&&c.supplemental_reports.length===1;
 document.querySelector('#pilotProgress').textContent=(figureIds.indexOf(c.figure_id)+1)+' / 50 figures · '+names[c.candidate]+' · '+(complete?'3 checks saved':'checks pending; rerun page builder to update');
 const heading=document.querySelector('#'+c.name+' h2');heading.textContent=(c.candidate==='original'?'PUBLISHED SOURCE · ':'AI REDRAW · ')+names[c.candidate]+' · '+c.title;
 document.querySelector('#'+c.name+' p.muted').textContent=c.figure_id+' · '+names[c.candidate]+' · fixed 50-figure pilot; two broad estimates and a separate focused arrow check.';
 const invalid=pilotMeta.invalid_outputs.find(r=>r.drawing===c.name);
 if(invalid){const warning=document.createElement('p');warning.className='notice invalid-output-warning';warning.textContent='Invalid SVG: this output did not render. The saved reports describe a broken-image placeholder, not drawing defects. This is an output-validity failure, excluded from successful-render comparisons. No repair was made. '+invalid.error;heading.after(warning);}
 const flag=pilotMeta.source_flags[c.figure_id];
 if(flag){const warning=document.createElement('p');warning.className='notice source-curation-warning';warning.textContent='Source curation flag: '+flag.reason+' '+(c.candidate==='original'?'This applies to the published source shown here.':'This concerns the paper source, not the AI redraw currently selected.')+' Frozen pilot reports and scores are unchanged.';heading.after(warning);}
 const panel=document.querySelector('#'+c.name+' .panel');
 const clarity=document.createElement('details');clarity.innerHTML='<summary>Separate clarity suggestions (not scored)</summary>' + c.reports.map(r=>'<h4>Pass '+r.pass+'</h4>'+((r.clarity_observations||[]).map(o=>'<p><strong>'+esc(o.location)+'</strong>: '+esc(o.evidence)+'<br>'+esc(o.possible_reading)+' (uncertain: '+esc(o.uncertain)+')</p>').join('')||'<p>None reported.</p>')).join('');panel.append(clarity);
}
figureSelect.onchange=updatePilotModels;modelSelect.onchange=updatePilotDrawing;updatePilotModels();
</script>'''
    page.write_text(text)
    print(page)
