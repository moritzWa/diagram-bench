#!/usr/bin/env python3
"""Redraw the 5 figures from MODEL-written explanatory layers (subagents, blind to the assistant's list),
then check every version against both lists. No score changes. Subscription only.
"""
import html
import json
import os
from pathlib import Path

import criteria_v3_compare as C
import criteria_v3_full as X
import criteria_v3_next as N
import criteria_v3_layer as L

ROOT = C.ROOT
OUT = ROOT / 'runs' / os.environ.get('OUT_NAME', 'criteria_v3_layer_model')
LAYER_DIR = os.environ.get('MODEL_LAYER_DIR', 'model_layers')
MINE_DIR = ROOT / 'runs/criteria_v3_layer'
FULL = ROOT / 'runs/criteria_v3_full'
MINE = {k: v for k, v in json.loads((MINE_DIR / 'layers.json').read_text()).items() if not k.startswith('_')}
MODEL = {}
for path in sorted((MINE_DIR / LAYER_DIR).glob('*.json')):
    data = json.loads(path.read_text())
    MODEL[data['figure_id']] = [p['point'] for p in data['points']]
IDS = [i for i in MINE if i in MODEL]
for module in (C, X, N, L):
    module.OUT = OUT
L.LAYERS = MODEL
L.IDS = IDS


def check(fig_id, list_name, items, role, image):
    folder = OUT / 'check' / list_name / role / fig_id
    numbered = '\n'.join(f'{i + 1}. {t}' for i, t in enumerate(items))
    text, _ = C.call(folder, C.JUDGE, 'medium', 'STATEMENTS:\n' + numbered + '\nReturn only the JSON.', L.HOW_SYSTEM, [image], timeout=500)
    how = C.json_from(text).get('how', [])
    if len(how) != len(items):
        raise RuntimeError(f'{fig_id} {list_name} {role} count')
    C.save(folder / 'report.json', {'how': how})
    return how


def old_mine(role, fig_id):
    path = MINE_DIR / 'layer_check' / role / fig_id / 'report.json'
    return json.loads(path.read_text())['how']


def drawn(how):
    return sum(1 for h in how if h == 'drawn') / max(1, len(how))


def collisions(svg):
    bad = ('text_text_overlap', 'text_shape_overlap', 'edge_through_node', 'node_overlap', 'text_overflow_container', 'text_clipped_canvas')
    kinds = N.metrics_for(svg)['kinds']
    return sum(kinds.get(k, 0) for k in bad)


def main():
    figs = {f['id']: f for f in C.figures()}
    rows = []
    for fig_id in IDS:
        fig = figs[fig_id]
        row = {'id': fig_id, 'title': fig['title'][:90]}
        try:
            L.draw(fig)
            new_png = OUT / 'draw' / fig_id / 'redraw.png'
            C.render(OUT / 'draw' / fig_id / 'redraw.svg', new_png)
            pub = ROOT / 'browser' / fig['image']
            prev = FULL / 'draw' / fig_id / 'redraw.png'
            mine_png = MINE_DIR / 'draw' / fig_id / 'redraw.png'
            images = {'published': pub, 'previous': prev, 'mine': mine_png, 'model': new_png}
            on_mine = {'published': old_mine('published', fig_id), 'previous': old_mine('previous', fig_id), 'mine': old_mine('layer', fig_id)}
            on_mine['model'] = check(fig_id, 'mine', MINE[fig_id], 'model', new_png)
            on_model = {role: check(fig_id, 'model', MODEL[fig_id], role, image) for role, image in images.items()}
            row['on_my_list'] = {k: drawn(v) for k, v in on_mine.items()}
            row['on_model_list'] = {k: drawn(v) for k, v in on_model.items()}
            row['cov_model_redraw'] = X.coverage_fixed(fig, 'model', new_png)
            row['cov_mine_redraw'] = json.loads((MINE_DIR / 'summary.json').read_text())
            row['cov_mine_redraw'] = next(r for r in row['cov_mine_redraw'] if r['id'] == fig_id)['cov_layer']
            row['words_model'] = L.svg_stats(OUT / 'draw' / fig_id / 'redraw.svg')['words']
            row['words_mine'] = L.svg_stats(MINE_DIR / 'draw' / fig_id / 'redraw.svg')['words']
            row['collisions_model'] = collisions(OUT / 'draw' / fig_id / 'redraw.svg')
            row['collisions_mine'] = collisions(MINE_DIR / 'draw' / fig_id / 'redraw.svg')
            print(f'{fig_id[:24]:26} drawn on MY list: published {row["on_my_list"]["published"]*100:3.0f} earlier {row["on_my_list"]["previous"]*100:3.0f}'
                  f' redraw-from-mine {row["on_my_list"]["mine"]*100:3.0f} redraw-from-model {row["on_my_list"]["model"]*100:3.0f}'
                  f' | on MODEL list: earlier {row["on_model_list"]["previous"]*100:3.0f} from-mine {row["on_model_list"]["mine"]*100:3.0f} from-model {row["on_model_list"]["model"]*100:3.0f}'
                  f' | kept mine {row["cov_mine_redraw"]*100:3.0f} model {row["cov_model_redraw"]*100:3.0f}'
                  f' | words {row["words_mine"]}/{row["words_model"]} collisions {row["collisions_mine"]}/{row["collisions_model"]}', flush=True)
        except (RuntimeError, OSError, ValueError, KeyError) as error:
            row['error'] = str(error)[:160]
            print('FAIL', fig_id, error, flush=True)
        rows.append(row)
    C.save(OUT / 'summary.json', rows)
    cards = []
    for row in rows:
        if 'error' in row:
            continue
        i = row['id']
        f = figs[i]
        cards.append(f'''<article><h2>{html.escape(f["title"][:100])}</h2>
<div class="four"><figure><img src="../../browser/{f["image"]}"><figcaption>Published</figcaption></figure>
<figure><img src="../criteria_v3_full/draw/{i}/redraw.png"><figcaption>Earlier redraw, no layer</figcaption></figure>
<figure><img src="../criteria_v3_layer/draw/{i}/redraw.png"><figcaption>Layer written by me</figcaption></figure>
<figure><img src="draw/{i}/redraw.png"><figcaption>Layer written by a model (blind to mine)</figcaption></figure></div>
<p>Layer points drawn, judged on <b>my list</b>: earlier {row["on_my_list"]["previous"]*100:.0f}%, from my layer {row["on_my_list"]["mine"]*100:.0f}%, from model layer {row["on_my_list"]["model"]*100:.0f}% (published {row["on_my_list"]["published"]*100:.0f}%).
On the <b>model's list</b>: earlier {row["on_model_list"]["previous"]*100:.0f}%, from my layer {row["on_model_list"]["mine"]*100:.0f}%, from model layer {row["on_model_list"]["model"]*100:.0f}%.
Collisions (program): mine {row["collisions_mine"]}, model {row["collisions_model"]}. Words: mine {row["words_mine"]}, model {row["words_model"]}.</p>
<details><summary>Layer written by the model</summary><ul>{"".join(f"<li>{html.escape(t)}</li>" for t in MODEL[i])}</ul></details>
<details><summary>Layer written by me</summary><ul>{"".join(f"<li>{html.escape(t)}</li>" for t in MINE[i])}</ul></details></article>''')
    (OUT / 'review.html').write_text(f'''<!doctype html><meta charset="utf-8"><title>Model-written layer</title>
<style>body{{margin:0;font:15px/1.4 Inter,ui-sans-serif,system-ui;background:#f4f5f6;color:#1c2630}}main{{max-width:1700px;margin:auto;padding:24px 18px 80px}}
article{{background:#fff;border:1px solid #dde2e6;border-radius:12px;padding:12px 16px;margin:14px 0}}.four{{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}}
img{{width:100%;max-height:460px;object-fit:contain;border:1px solid #e6eaee;background:#fafafa}}figcaption{{color:#5e6c76;font-size:13px}}h2{{font-size:17px}}li{{font-size:13px}}</style>
<main><h1>Does a model-written explanatory layer work as well as mine?</h1><p>Nothing here changes any score.</p>{"".join(cards)}</main>''')
    print('page', OUT / 'review.html')


if __name__ == '__main__':
    main()
