#!/usr/bin/env python3
"""One repair pass: feed the program-found collisions back to the drawer, check nothing was lost.

usage: criteria_v3_repair.py <source run dir name under runs/> <model layer dir under runs/criteria_v3_layer>
No score changes. Subscription only. The drawer is told to move things, not to change content.
"""
import html
import json
import sys
from pathlib import Path

import criteria_v3_compare as C
import criteria_v3_full as X
import criteria_v3_next as N
import criteria_v3_layer as L
import render as R

ROOT = C.ROOT
SRC_NAME = sys.argv[1] if len(sys.argv) > 1 else 'criteria_v3_layer_model'
LAYER_DIR = sys.argv[2] if len(sys.argv) > 2 else 'model_layers'
SRC = ROOT / 'runs' / SRC_NAME
OUT = ROOT / 'runs' / (SRC_NAME + '_repaired')
MINE_DIR = ROOT / 'runs/criteria_v3_layer'
LAYERS = {}
for path in sorted((MINE_DIR / LAYER_DIR).glob('*.json')):
    data = json.loads(path.read_text())
    LAYERS[data['figure_id']] = [p['point'] for p in data['points']]
for module in (C, X, N, L):
    module.OUT = OUT
BAD = ('text_text_overlap', 'text_shape_overlap', 'edge_through_node', 'node_overlap', 'text_overflow_container', 'text_clipped_canvas')
ORDER = {k: i for i, k in enumerate(BAD)}


def findings_for(svg_path):
    from playwright.sync_api import sync_playwright
    W, H = 1600, 1200
    text = svg_path.read_text()
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=R.CHROME[-1] if R.CHROME else None)
        page = browser.new_page(viewport={'width': W, 'height': H}, device_scale_factor=1)
        page.set_content(f"<html><body style='margin:0;background:#fff'>{R.prep_svg(text)}</body></html>")
        raw = page.evaluate(R.JS)
        findings, _ = R.compute(raw, 0.010 * W, 0.007 * W, {})
        browser.close()
    return sorted([f for f in findings if f['kind'] in BAD], key=lambda f: ORDER[f['kind']])


def describe(finding):
    box = finding['box']
    texts = ' | '.join(t[:50] for t in finding.get('texts') or [])
    where = f'near x={box[0]:.0f}, y={box[1]:.0f} (size {box[2]:.0f}x{box[3]:.0f})'
    return f'- {finding["kind"]} {where}' + (f', text: {texts}' if texts else '')


SYSTEM = 'You fix layout defects in an SVG without changing its content. Reply with SVG only.'


def repair_prompt(svg, findings):
    lines = '\n'.join(describe(f) for f in findings[:25])
    return (
        'Below is an SVG figure and a list of layout defects that a program measured in it.\n'
        'Fix these defects by moving, resizing or rerouting elements.\n'
        'Rules:\n'
        '- Keep every piece of text and every shape, arrow and relationship the figure has now. Do not add or remove content and do not reword anything.\n'
        '- Keep the canvas at 1600 by 1200 and keep the output format: one self-contained SVG, real <text>, generic fonts, no text under 16px, no images or scripts.\n'
        '- A shape that is meant to sit inside a larger shape (a nucleus in a cell, an icon in a box) is not a defect. Ignore findings that are clearly intended nesting.\n'
        '- Where a label overlaps a line or another label, move the label into clear space next to what it names, or reroute the line around it.\n'
        'Reply with the complete corrected SVG only. It starts with <svg and ends with </svg>.\n\n'
        'DEFECTS:\n' + lines + '\n\nSVG:\n' + svg)


def drawn(how):
    return sum(1 for h in how if h == 'drawn') / max(1, len(how))


def main():
    figs = {f['id']: f for f in C.figures()}
    rows = []
    for fig_id in LAYERS:
        fig = figs[fig_id]
        row = {'id': fig_id, 'title': fig['title'][:90]}
        try:
            src_svg = SRC / 'draw' / fig_id / 'redraw.svg'
            before = findings_for(src_svg)
            folder = OUT / 'draw' / fig_id
            svg_path = folder / 'redraw.svg'
            if not (svg_path.exists() and '<svg' in svg_path.read_text()[:200]):
                text, _ = C.call(folder, C.DRAWER, 'low', repair_prompt(src_svg.read_text(), before), SYSTEM, [], timeout=900)
                svg = C.extract_svg(text)
                if not svg:
                    raise RuntimeError('no svg')
                svg_path.write_text(svg)
            png = folder / 'redraw.png'
            C.render(svg_path, png)
            after = findings_for(svg_path)
            row['collisions_before'], row['collisions_after'] = len(before), len(after)
            items = LAYERS[fig_id]
            folder_chk = OUT / 'check' / fig_id
            numbered = '\n'.join(f'{i + 1}. {t}' for i, t in enumerate(items))
            text, _ = C.call(folder_chk, C.JUDGE, 'medium', 'STATEMENTS:\n' + numbered + '\nReturn only the JSON.', L.HOW_SYSTEM, [png], timeout=500)
            how = C.json_from(text)['how']
            row['drawn_after'] = drawn(how)
            row['drawn_before'] = drawn(json.loads((SRC / 'check' / 'model' / 'model' / fig_id / 'report.json').read_text())['how']) \
                if (SRC / 'check' / 'model' / 'model' / fig_id / 'report.json').exists() else None
            row['kept_after'] = X.coverage_fixed(fig, 'repaired', png)
            cov_before = SRC / 'cov_model' / fig_id / 'report.json'
            row['kept_before'] = json.loads(cov_before.read_text())['share'] if cov_before.exists() else None
            row['words_before'] = L.svg_stats(src_svg)['words']
            row['words_after'] = L.svg_stats(svg_path)['words']
            print(f'{fig_id[:24]:26} collisions {row["collisions_before"]:2} -> {row["collisions_after"]:2} | drawn on own list {row["drawn_before"]} -> {row["drawn_after"]:.2f}'
                  f' | kept {row["kept_before"]} -> {row["kept_after"]:.2f} | words {row["words_before"]} -> {row["words_after"]}', flush=True)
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
        cards.append(f'''<article><h2>{html.escape(row["title"])}</h2>
<div class="two"><figure><img src="../{SRC_NAME}/draw/{i}/redraw.png"><figcaption>Before repair</figcaption></figure>
<figure><img src="draw/{i}/redraw.png"><figcaption>After one repair pass</figcaption></figure></div>
<p>Collisions found by the program: {row["collisions_before"]} &rarr; {row["collisions_after"]}. Layer points drawn: {row["drawn_before"]} &rarr; {row["drawn_after"]:.2f}. Content kept: {row["kept_before"]} &rarr; {row["kept_after"]:.2f}. Words: {row["words_before"]} &rarr; {row["words_after"]}.</p></article>''')
    (OUT / 'review.html').write_text(f'''<!doctype html><meta charset="utf-8"><title>Repair pass</title>
<style>body{{margin:0;font:15px/1.4 Inter,ui-sans-serif,system-ui;background:#f4f5f6;color:#1c2630}}main{{max-width:1500px;margin:auto;padding:24px 18px 80px}}
article{{background:#fff;border:1px solid #dde2e6;border-radius:12px;padding:12px 16px;margin:14px 0}}.two{{display:grid;grid-template-columns:1fr 1fr;gap:10px}}
img{{width:100%;max-height:600px;object-fit:contain;border:1px solid #e6eaee;background:#fafafa}}figcaption{{color:#5e6c76;font-size:13px}}h2{{font-size:17px}}</style>
<main><h1>One repair pass on the collisions</h1><p>The drawer got the program's list of overlaps and was told to move things without changing content. Nothing here changes a score.</p>{"".join(cards)}</main>''')
    print('page', OUT / 'review.html')


if __name__ == '__main__':
    main()
