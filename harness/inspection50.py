#!/usr/bin/env python3
"""Build an offline, seeded 50-row inspection page from saved results. No model calls."""
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'viewer/inspection50.html'
SEED = 20261125
MODELS = [('original', 'Published original'), ('openai__gpt-6.1-sol', 'GPT-6.1 Sol'), ('openai__gpt-6.2-astra', 'GPT-6.2 Astra'), ('openai__gpt-6.2-sol', 'GPT-6.2 Sol'), ('openai__gpt-6-luna', 'GPT-6 Luna'), ('anthropic__claude-fable-5-2', 'Claude Fable 5.2'), ('anthropic__claude-opus-5-5', 'Claude Opus 5.5'), ('anthropic__claude-sonnet-5-5', 'Claude Sonnet 5.5'), ('anthropic__claude-haiku-5-5', 'Claude Haiku 5.5')]


def load(path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def main():
    facts = load(ROOT / 'runs/bench_facts/facts_all.json')
    figures = {f['id']: f for f in load(ROOT / 'browser/frozen_selection.json')['figures']}
    ids = random.Random(SEED).sample(sorted(facts), 50)
    rows = []
    for fid in ids:
        f = figures[fid]
        row = {'id': fid, 'title': f['title'], 'caption': f['caption'], 'field': f['field'], 'url': f.get('url'), 'facts': facts[fid], 'hints': load(ROOT / 'runs/hints_v5/hints_all.json').get(fid, []), 'models': []}
        for key, name in MODELS:
            folder = ROOT / 'runs/bench_v1' / key / fid
            score = load(ROOT / 'runs/bench_judge' / key / fid / 'report.json')
            receipt = load(folder / 'receipt.json', {})
            image = ROOT / 'browser' / f['image'] if key == 'original' else folder / 'redraw.png'
            visual = load(ROOT / 'runs/bench_visual_v2_detail' / key / fid / 'report.json')
            row['models'].append({'key': key, 'name': name, 'image': '../' + str(image.relative_to(ROOT)) if image.exists() else None, 'score': score, 'refused': 'provider.content-filter' in receipt.get('error', ''), 'error': receipt.get('error', ''), 'visual': visual})
        rows.append(row)
    data = json.dumps(rows, ensure_ascii=False).replace('</', r'<\/')
    page = r'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Diagram benchmark · 50 random figures</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#202a36;background:#f2f4f7;font:15px/1.5 system-ui,sans-serif}header{padding:28px 32px 12px;background:white;border-bottom:1px solid #d6dce4}h1{margin:0;font-size:28px}h2{margin:0;font-size:20px}p{margin:8px 0}.muted{color:#59677a}.note{padding:12px;background:#fff3d7;border-left:4px solid #b27b10}.toolbar{position:sticky;top:0;background:#fffef8;z-index:5;padding:12px 32px;box-shadow:0 2px 6px #17233518;display:flex;gap:18px;align-items:center;flex-wrap:wrap}input[type=search]{padding:8px;width:280px}button,select{padding:7px;cursor:pointer}.models{display:flex;gap:12px;flex-wrap:wrap}main{padding:0 24px 60px}.row{margin:24px 0 40px}.rowhead{margin-bottom:12px}.strip{display:flex;gap:12px;overflow-x:auto;align-items:flex-start;padding-bottom:16px;scroll-snap-type:x proximity}.card{flex:0 0 510px;background:white;border:1px solid #d6dce4;border-radius:14px;padding:12px;scroll-snap-align:start}.cardhead{display:flex;justify-content:space-between;gap:12px;align-items:center;margin-bottom:8px;font-weight:650}.score{font-variant-numeric:tabular-nums;color:#194e68}.image{display:block;width:100%;height:490px;object-fit:contain;background:white;border:1px solid #edf0f3;border-radius:1px;cursor:zoom-in}.placeholder{height:490px;padding:30px;background:#fff0ed;color:#813f34}details{margin-top:10px}summary{cursor:pointer;font-weight:550}ol{padding-left:28px}li{margin:8px 0}.rating{display:inline-block;font-weight:600;margin-right:6px}.yes{color:#176340}.partly{color:#926307}.no{color:#a32b30}.source{font-size:13px}.visual{background:#fff7df;padding:8px;margin-top:10px}dialog{border:0;padding:14px;max-width:96vw;max-height:96vh;background:white}dialog::backdrop{background:#10151edb}dialog img{display:block;max-width:90vw;max-height:86vh;object-fit:contain}dialog button{float:right}a{color:#225b8f}table{border-collapse:collapse;margin:12px 0}td,th{padding:5px 14px 5px 0;text-align:left}.empty{padding:30px} @media(max-width:600px){header{padding:18px}main{padding:0 12px}.toolbar{padding:10px}.card{flex-basis:90vw}.image,.placeholder{height:420px}}
</style>
<header><h1>50 random figures, all eight models</h1><p>One vertical page of figures. Scroll sideways within each figure to compare models. Click any image to enlarge it.</p>
<p class="note"><strong>Scores are facts kept, not overall quality.</strong> Each fact earns 1 for yes, ½ for partly and 0 for no. Percentages average those judgments. Refusals are separate, never zero scores. Published figures helped define the facts, so their near-perfect scores are not independent validation.</p>
<p class="muted">Seed 20261125. Sampled uniformly from the 420 scored rows, without looking at scores. Azure and NASA are outside this cohort. Everyone received the same paper brief and hints for each row. One generation per model.</p>
<details open><summary>Visual quality</summary><p>Visual assessments for this 50-row sample are being added. The revised evaluator checks the whole image plus four detail crops for text collisions, grouping, connector routing and explanatory clarity. Each card shows no/partly/yes ratings with visible evidence. These are experimental model judgments, not validated human ratings. They remain separate from facts kept; no combined overall score is defined. The earlier lenient 10-row pilot is not used here.</p></details>
<details><summary>Full-cohort content results</summary><div id="overall"></div><p class="muted">All-row scores exclude each model’s refusals. Common-row scores use the same 381 rows for all eight models. Small differences do not establish a reliable winner.</p></details>
</header><div class="toolbar"><input id="search" type="search" placeholder="Filter by title, field or figure ID" aria-label="Filter figures"><span id="count"></span><label>Card width <select id="width"><option value="510">Normal</option><option value="740">Large</option><option value="1050">Extra large</option></select></label><div class="models" id="filters"></div></div><main id="rows"></main><dialog id="zoom"><button id="close">Close</button><img id="zoomimg" alt="Enlarged figure"></dialog>
<script>
const data=DATA, overall=OVERALL;
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const percent=x=>(100*x).toFixed(1)+'%';
const shown=new Set(data[0].models.map(m=>m.key));
const labels=Object.fromEntries(data[0].models.map(m=>[m.key,m.name]));
document.querySelector('#overall').innerHTML='<table><tr><th>Model</th><th>Facts kept (all scored rows)</th><th>Facts kept (common 381 rows)</th></tr>'+Object.entries(overall.models).map(([key,r])=>`<tr><td>${esc(labels[key])}</td><td>${r.mean_pct.toFixed(1)}% (${r.scored} rows)</td><td>${r.common_pct.toFixed(1)}%</td></tr>`).join('')+'</table>';
document.querySelector('#filters').innerHTML=data[0].models.map(m=>`<label><input type="checkbox" checked value="${esc(m.key)}"> ${esc(m.name)}</label>`).join('');
document.querySelector('#filters').onchange=e=>{e.target.checked?shown.add(e.target.value):shown.delete(e.target.value);render()};
function render(){const term=document.querySelector('#search').value.toLowerCase();let rows=data.filter(r=>[r.title,r.field,r.id].join(' ').toLowerCase().includes(term));document.querySelector('#count').textContent=rows.length+' / 50 figures';document.querySelector('#rows').innerHTML=rows.map(r=>`<section class="row" id="${esc(r.id)}"><div class="rowhead"><h2>${data.indexOf(r)+1}. ${esc(r.title)}</h2><div class="muted source">${esc(r.field)} · ${esc(r.id)} · <a href="${esc(r.url)}" target="_blank" rel="noopener">Source</a></div><details><summary>Caption and shared hints</summary><p>${esc(r.caption)}</p><h3>Hints given to every model</h3>${r.hints.length?'<ul>'+r.hints.map(h=>'<li>'+esc(h)+'</li>').join('')+'</ul>':'<p>No extra hints.</p>'}</details></div><div class="strip">${r.models.filter(m=>shown.has(m.key)).map(m=>`<div class="card"><div class="cardhead"><span>${esc(m.name)}</span><span class="score">${m.score?percent(m.score.kept)+' facts kept':m.refused?'Refused':'Not scored'}</span></div>${m.image?`<img class="image" loading="lazy" src="${esc(m.image)}" alt="${esc(m.name+' · '+r.id)}">`:`<div class="placeholder"><strong>${m.refused?'Provider refusal':'Image unavailable'}</strong><p>${esc(m.error)}</p></div>`}${m.score?`<details><summary>Fact-by-fact score (${m.score.n} facts)</summary><ol>${r.facts.map((f,i)=>`<li><span class="rating ${esc(m.score.shown[i])}">${esc(m.score.shown[i])}</span>${esc(f.fact)}</li>`).join('')}</ol></details>`:''}<div class="muted source">Visual quality: ${m.visual?'experimental pilot only':'not scored'}</div>${m.visual?`<details class="visual"><summary>Experimental visual observations</summary>${Object.entries(m.visual.criteria).map(([k,v])=>`<p><strong>${esc(k.replaceAll('_',' '))}: ${esc(v.rating)}</strong>${v.uncertain?' (uncertain)':''}<br>${esc(v.evidence)} ${esc(v.gap)}</p>`).join('')}</details>`:''}</div>`).join('')}</div></section>`).join('');document.querySelectorAll('.card').forEach(c=>c.style.flexBasis=document.querySelector('#width').value+'px')}
document.querySelector('#search').oninput=render;document.querySelector('#width').onchange=render;
document.querySelector('#rows').onclick=e=>{if(e.target.matches('img.image')){document.querySelector('#zoomimg').src=e.target.src;document.querySelector('#zoom').showModal()}};
document.querySelector('#close').onclick=()=>document.querySelector('#zoom').close();document.querySelector('#zoom').onclick=e=>{if(e.target===e.currentTarget)e.currentTarget.close()};
render();
</script></html>'''
    overall = load(ROOT / 'runs/bench_judge/comparison_summary.json')
    page = page.replace('DATA, overall=OVERALL', data + ', overall=' + json.dumps(overall))
    page = page.replace('experimental pilot only', 'assessed (experimental)').replace('Experimental visual observations', 'Visual ratings and visible defects')
    OUT.write_text(page)
    OUT.with_suffix('.sample.json').write_text(json.dumps({'seed': SEED, 'ids': ids}, indent=2))
    print(OUT)
    print('rows', len(rows), 'image paths', sum(m['image'] is not None for r in rows for m in r['models']))


if __name__ == '__main__':
    main()
