#!/usr/bin/env python3
"""Layer v3 (points describe the subject, not the page) on 8 figures. No model judge. No score changes.

Compares four versions side by side: published, no-layer baseline, layer v2 (could leak layout), layer v3.
Deterministic checks only: program-found overlaps, and a word scan that flags layout wording in v3 points.
usage (needs bs4, lxml, playwright): criteria_v3_nolayout.py
"""
import html
import json
import os
import re
from pathlib import Path

import criteria_v3_batch as BT
import criteria_v3_compare as C
import criteria_v3_full as X
import criteria_v3_layer as L
import criteria_v3_repair as R2

ROOT = C.ROOT
OUT_NAME = os.environ.get('OUT_NAME', 'criteria_v3_nolayout')
OUT = ROOT / 'runs' / OUT_NAME
PRIOR_NAME = os.environ.get('PRIOR_NAME', 'criteria_v3_nolayout')
PRIOR = ROOT / 'runs' / PRIOR_NAME if OUT_NAME != 'criteria_v3_nolayout' else None
LAYER_SRC = ROOT / 'runs' / os.environ['LAYER_SRC'] / 'layers' if os.environ.get('LAYER_SRC') else None
DEPICT_LINE = os.environ.get('DEPICT_LINE', '')
for module in (BT, C, X, L, R2):
    module.OUT = OUT
BT.BATCH = OUT

FIGS = {
    'pmc-PMC13670170-f6': dict(image='data/pmc/PMC13670170/f6.jpg', brief='runs/criteria_v3_full/source',
                               base='runs/criteria_v3_full/draw', v2='runs/criteria_v3_layer_model_v2_repaired/draw',
                               v2_layers='runs/criteria_v3_layer/model_layers_v2', label='SSd (immunology)'),
    'arxiv-2611.02652-f1': dict(image='data/arxiv/2611.02652/f1.jpg', brief='runs/criteria_v3_full/source',
                                base='runs/criteria_v3_full/draw', v2='runs/criteria_v3_layer_model_v2_repaired/draw',
                                v2_layers='runs/criteria_v3_layer/model_layers_v2', label='Optics workflow'),
    'arxiv-2610.02945-f1': dict(image='data/arxiv/2610.02945/f1.jpg', brief='runs/criteria_v3_batch/source',
                                base='runs/criteria_v3_batch/draw', v2='runs/criteria_v3_batch/draw_repaired',
                                v2_layers='runs/criteria_v3_batch/layers', label='cs.AI framework'),
    'arxiv-2611.12741-f3': dict(image='data/arxiv/2611.12741/f3.jpg', brief='runs/criteria_v3_batch/source',
                                base='runs/criteria_v3_batch/draw', v2='runs/criteria_v3_batch/draw_repaired',
                                v2_layers='runs/criteria_v3_batch/layers', label='math.OC dependencies'),
    'arxiv-2611.02705-f5': dict(image='data/arxiv/2611.02705/f5.jpg', brief='runs/criteria_v3_batch/source',
                                base='runs/criteria_v3_batch/draw', v2='runs/criteria_v3_batch/draw_repaired',
                                v2_layers='runs/criteria_v3_batch/layers', label='cs.DC systems'),
    'pmc-PMC13661397-f4': dict(image='data/pmc/PMC13661397/f4.jpg', brief='runs/criteria_v3_batch/source',
                               base='runs/criteria_v3_batch/draw', v2='runs/criteria_v3_batch/draw_repaired',
                               v2_layers='runs/criteria_v3_batch/layers', label='MitoQ (infectious disease)'),
    'pmc-PMC13656037-f3': dict(image='data/pmc/PMC13656037/f3.jpg', brief='runs/criteria_v3_batch/source',
                               base='runs/criteria_v3_batch/draw', v2='runs/criteria_v3_batch/draw_repaired',
                               v2_layers='runs/criteria_v3_batch/layers', label='NET formation (microbiology)'),
    'pmc-PMC13650427-f6': dict(image='data/pmc/PMC13650427/f6.jpg', brief='runs/criteria_v3_batch/source',
                               base='runs/criteria_v3_batch/draw', v2='runs/criteria_v3_batch/draw_repaired',
                               v2_layers='runs/criteria_v3_batch/layers', label='Pharmacology (PI3K/PD-L1)'),
}

BLOCK3 = (
    'EXPLANATORY LAYER (required content)\n\n'
    'The published figure does more than restate the text. Comparing it with the text of the paper, the points below are '
    'what the figure makes clear about the subject that the text does not state in words, or states only in passing. '
    'They are required content of your figure: a reader who looks only at your figure should come away understanding them. '
    'The points describe the subject, not a page. How to arrange and draw them is your decision. '
    'Do not add anything that these points and the BRIEF do not support.\n\n{items}\n\n'
)
LEAK = re.compile(r'\b(panels?|columns?|rows?|top|bottom|left|right|boxe?s?|arrows?|icons?|colou?rs?|colou?red|dashed|dotted|'
                  r'legend|drawn|draws?|depicted|diagram|figure|schematic|layout|inset|blue|orange|red|green|purple|yellow|solid|bold)\b', re.I)


def points_for(fig_id):
    path = (LAYER_SRC or OUT / 'layers') / f'{fig_id}.json'
    if not path.exists():
        return None
    return [p['point'] for p in json.loads(path.read_text())['points']]


def old_points(fig_id, cfg):
    path = ROOT / cfg['v2_layers'] / f'{fig_id}.json'
    if not path.exists():
        return []
    data = json.loads(path.read_text())
    return [p['point'] if isinstance(p, dict) else p for p in data['points']]


def prompt(fig_id, cfg, points):
    brief = (ROOT / cfg['brief'] / fig_id / 'brief.md').read_text()
    base = X.draw_prompt(brief)
    marker = 'OUTPUT FORMAT (hard requirements)'
    head, tail = base.split(marker, 1)
    if DEPICT_LINE:
        head = head.rstrip('\n') + '\n- ' + DEPICT_LINE + '\n\n'
    return head + BLOCK3.format(items='\n'.join(f'- {p}' for p in points)) + marker + tail


def esc(value):
    return html.escape(str(value), quote=True)


def main():
    rows = []
    for fig_id, cfg in FIGS.items():
        row = {'id': fig_id, 'label': cfg['label']}
        points = points_for(fig_id)
        if points is None:
            row['error'] = 'no layer file'
            rows.append(row)
            continue
        try:
            row['leaks'] = [(i + 1, sorted({m.group(0).lower() for m in LEAK.finditer(p)})) for i, p in enumerate(points) if LEAK.search(p)]
            lay_dir = OUT / 'draw_layer' / fig_id
            lay_svg = lay_dir / 'redraw.svg'
            if not (lay_svg.exists() and '<svg' in lay_svg.read_text()[:200]):
                text, _ = C.call(lay_dir, C.DRAWER, 'low', prompt(fig_id, cfg, points), 'Draw the figure. Reply with SVG only.', [], timeout=900)
                svg = C.extract_svg(text)
                if not svg:
                    raise RuntimeError('no svg (layered)')
                lay_svg.write_text(svg)
            C.render(lay_svg, lay_dir / 'redraw.png')
            before = R2.findings_for(lay_svg)
            rep_dir = OUT / 'draw_repaired' / fig_id
            rep_svg = rep_dir / 'redraw.svg'
            if not (rep_svg.exists() and '<svg' in rep_svg.read_text()[:200]):
                text, _ = C.call(rep_dir, C.DRAWER, 'low', R2.repair_prompt(lay_svg.read_text(), before), R2.SYSTEM, [], timeout=900)
                svg = C.extract_svg(text)
                if not svg:
                    raise RuntimeError('no svg (repair)')
                rep_svg.write_text(svg)
            C.render(rep_svg, rep_dir / 'redraw.png')
            base_svg = ROOT / cfg['base'] / fig_id / 'redraw.svg'
            v2_svg = ROOT / cfg['v2'] / fig_id / 'redraw.svg'
            row['collisions'] = {'baseline': len(R2.findings_for(base_svg)), 'v2_layer': len(R2.findings_for(v2_svg)),
                                 'v3_before_repair': len(before), 'v3_after_repair': len(R2.findings_for(rep_svg))}
            if PRIOR:
                prior_svg = PRIOR / 'draw_repaired' / fig_id / 'redraw.svg'
                row['prior'] = {'collisions': len(R2.findings_for(prior_svg)), 'words': L.svg_stats(prior_svg)['words'],
                                'shapes': L.svg_stats(prior_svg)['non_rect_shapes']}
            row['words'] = {'baseline': L.svg_stats(base_svg)['words'], 'v2_layer': L.svg_stats(v2_svg)['words'], 'v3': L.svg_stats(rep_svg)['words']}
            row['shapes'] = {'baseline': L.svg_stats(base_svg)['non_rect_shapes'], 'v2_layer': L.svg_stats(v2_svg)['non_rect_shapes'], 'v3': L.svg_stats(rep_svg)['non_rect_shapes']}
            print(f'{fig_id[:24]:26} collisions base {row["collisions"]["baseline"]:2} v2 {row["collisions"]["v2_layer"]:2} v3 {row["collisions"]["v3_before_repair"]:2} -> {row["collisions"]["v3_after_repair"]:2}'
                  f' | words base {row["words"]["baseline"]} v2 {row["words"]["v2_layer"]} v3 {row["words"]["v3"]}'
                  f' | non-rect shapes base {row["shapes"]["baseline"]} v2 {row["shapes"]["v2_layer"]} v3 {row["shapes"]["v3"]}'
                  f' | layout words in {len(row["leaks"])} of {len(points)} points'
                  + (f' | prior v3: words {row["prior"]["words"]} shapes {row["prior"]["shapes"]} collisions {row["prior"]["collisions"]}' if PRIOR else ''), flush=True)
        except (RuntimeError, OSError, ValueError, KeyError) as error:
            row['error'] = str(error)[:160]
            print('FAIL', fig_id, error, flush=True)
        rows.append(row)
        C.save(OUT / 'summary.json', rows)
    cards = []
    for row in rows:
        fig_id = row['id']
        cfg = FIGS[fig_id]
        if 'error' in row:
            cards.append(f'<article><h2>{esc(row["label"])}</h2><p>not completed: {esc(row["error"])}</p></article>')
            continue
        v3_points = points_for(fig_id)
        leaks = ''.join(f'<li>point {n}: {esc(", ".join(w))}</li>' for n, w in row['leaks']) or '<li>none</li>'
        prior_fig = (f'<figure><img src="../{PRIOR_NAME}/draw_repaired/{fig_id}/redraw.png"><figcaption>Same points, without the added line</figcaption></figure>' if PRIOR else '')
        new_label = ('Same points, with the line: ' + DEPICT_LINE) if PRIOR else 'Layer v3 (subject only)'
        cards.append(f'''<article><h2>{esc(row["label"])}</h2>
<div class="{"five" if PRIOR else "four"}"><figure><img src="../../browser/{esc(cfg["image"])}"><figcaption>Published</figcaption></figure>
<figure><img src="../../{esc(cfg["base"])}/{fig_id}/redraw.png"><figcaption>No layer</figcaption></figure>
<figure><img src="../../{esc(cfg["v2"])}/{fig_id}/redraw.png"><figcaption>Layer v2 (could describe the layout)</figcaption></figure>
{prior_fig}<figure><img src="draw_repaired/{fig_id}/redraw.png"><figcaption>{new_label}, after repair</figcaption></figure></div>
<p>Overlaps found by program: no layer {row["collisions"]["baseline"]}, v2 {row["collisions"]["v2_layer"]}, v3 {row["collisions"]["v3_before_repair"]} before repair and {row["collisions"]["v3_after_repair"]} after.
Words in the drawing: {row["words"]["baseline"]} / {row["words"]["v2_layer"]} / {row["words"]["v3"]}.</p>
<details open><summary>Points given to the drawer ({len(v3_points)})</summary><ul>{"".join(f"<li>{esc(p)}</li>" for p in v3_points)}</ul>
<p class="m">Layout-type words found in v3 points:</p><ul>{leaks}</ul></details>
<details><summary>v2 points, for comparison</summary><ul>{"".join(f"<li>{esc(p)}</li>" for p in old_points(fig_id, cfg))}</ul></details></article>''')
    (OUT / 'review.html').write_text(f'''<!doctype html><meta charset="utf-8"><title>Layer test</title>
<style>body{{margin:0;font:15px/1.4 Inter,ui-sans-serif,system-ui;background:#f4f5f6;color:#1c2630}}main{{max-width:1700px;margin:auto;padding:24px 18px 80px}}
article{{background:#fff;border:1px solid #dde2e6;border-radius:12px;padding:12px 16px;margin:14px 0}}.four{{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}}.five{{display:grid;grid-template-columns:repeat(5,1fr);gap:6px}}
img{{width:100%;max-height:480px;object-fit:contain;border:1px solid #e6eaee;background:#fafafa}}figcaption,.m{{color:#5e6c76;font-size:13px}}h2{{font-size:17px}}li{{font-size:13px}}</style>
<main><h1>{"Does one extra drawing instruction bring anatomical structures back?" if PRIOR else "Does the layer still help when it does not describe the layout?"}</h1><p>No model judge was used. Nothing here changes a score.</p>{"".join(cards)}</main>''')
    print('page', OUT / 'review.html')


if __name__ == '__main__':
    main()
