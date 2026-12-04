#!/usr/bin/env python3
"""Tests 1, 2 and 5 from runs/criteria_v3_full/NEXT_TESTS.md. No score changes. Subscription only.

1. For each fixed fact, is it drawn, only labeled, or missing? Published figure is the baseline.
2. Does the full-paper brief state each fact? Text only.
5. Do judge defect flags agree with programmatic SVG metrics?
"""
import html
import json
import sys
from pathlib import Path

import criteria_v3_compare as C
import criteria_v3_fix_probe as F
import render as R

ROOT = C.ROOT
FULL = ROOT / 'runs/criteria_v3_full'
FIX = ROOT / 'runs/criteria_v3_fix'
OUT = ROOT / 'runs/criteria_v3_next'
C.OUT = OUT
BAFF = 'pmc-PMC13752573-f1'


def probe_figs():
    return [f for f in C.figures() if (FULL / 'draw' / f['id'] / 'redraw.png').exists()]


def items_for(fig_id):
    return json.loads((FIX / 'coverage' / fig_id / 'report.json').read_text())['items']


DRAW_SYSTEM = (
    'For each numbered fact, say how THIS image shows it.\n'
    'drawn: a depicted object, structure, place or icon carries the fact, not only its words.\n'
    'labeled: only text, a label, or words inside a box state it.\n'
    'missing: it is not in the image.\n'
    'A plain box of text is labeled, even if the box is colored. A drawn cell, vessel, molecule, '
    'membrane or device is drawn.\n'
    'Return only JSON: {"how":["drawn","labeled","missing"]} with one entry per fact, in order.\n'
)
SOURCE_SYSTEM = (
    'The BRIEF is paper text. For each numbered fact, does the BRIEF state that fact? '
    'yes or no. Do not infer from general knowledge.\n'
    'Return only JSON: {"in_brief":[true,false]} with one entry per fact, in order.\n'
)


def classify(fig_id, role, image, items):
    folder = OUT / 'drawn' / role / fig_id
    numbered = '\n'.join(f'{i + 1}. {item["fact"]}' for i, item in enumerate(items))
    text, _ = C.call(folder, C.JUDGE, 'medium', 'FACTS:\n' + numbered + '\nReturn only the JSON.',
                     DRAW_SYSTEM, [image], timeout=500)
    how = C.json_from(text).get('how', [])
    if len(how) != len(items):
        raise RuntimeError(f'{fig_id} {role} count {len(how)} != {len(items)}')
    C.save(folder / 'report.json', {'how': how})
    return how


def in_brief(fig_id, brief, items):
    folder = OUT / 'in_brief' / fig_id
    numbered = '\n'.join(f'{i + 1}. {item["fact"]}' for i, item in enumerate(items))
    text, _ = C.call(folder, C.JUDGE, 'low', 'BRIEF:\n' + brief[:24000] + '\nFACTS:\n' + numbered + '\nReturn only the JSON.',
                     SOURCE_SYSTEM, [], timeout=500)
    flags = C.json_from(text).get('in_brief', [])
    if len(flags) != len(items):
        raise RuntimeError(f'{fig_id} brief count')
    C.save(folder / 'report.json', {'in_brief': flags})
    return flags


def share(how, kind):
    return sum(1 for x in how if x == kind) / max(1, len(how))


def metrics_for(svg):
    from playwright.sync_api import sync_playwright
    W, H = 1600, 1200
    text = svg.read_text()
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=R.CHROME[-1] if R.CHROME else None)
        page = browser.new_page(viewport={'width': W, 'height': H}, device_scale_factor=1)
        page.set_content(f"<html><body style='margin:0;background:#fff'>{R.prep_svg(text)}</body></html>")
        raw = page.evaluate(R.JS)
        findings, summary = R.compute(raw, 0.010 * W, 0.007 * W, {})
        browser.close()
    kinds = {}
    for finding in findings:
        kinds[finding['kind']] = kinds.get(finding['kind'], 0) + 1
    return {'summary': summary, 'kinds': kinds, 'n': len(findings)}


def program_check():
    rows = []
    for fig in probe_figs():
        report = json.loads((FULL / 'generated' / fig['id'] / 'report.json').read_text())
        flags = {k: report[k]['level'] for k in ('connectors', 'labels', 'layout')}
        svg = FULL / 'draw' / fig['id'] / 'redraw.svg'
        try:
            metrics = metrics_for(svg)
        except Exception as error:
            rows.append({'id': fig['id'], 'error': str(error)[:160], 'flags': flags})
            continue
        kinds = metrics['kinds']
        program = {
            'labels': 'no' if metrics['summary'].get('min_font_px', 99) < 14 or kinds.get('text_text_overlap', 0) else 'yes',
            'connectors': 'no' if kinds.get('edge_crossing', 0) >= 4 or kinds.get('dangling_connector', 0) else 'yes',
            'layout': 'no' if kinds.get('node_overlap', 0) >= 3 or kinds.get('element_clipped_canvas', 0) else 'yes',
        }
        rows.append({'id': fig['id'], 'flags': flags, 'program': program, 'kinds': kinds,
                     'min_font': metrics['summary'].get('min_font_px')})
        print('metrics', fig['id'][:24], program, 'judge', flags, flush=True)
    C.save(OUT / 'program.json', rows)
    return rows


def page(rows, program):
    cards = []
    for row in rows:
        cards.append(
            f'<tr><td>{html.escape(row["id"][:28])}</td>'
            f'<td>{row["pub_drawn"]*100:.0f}%</td><td>{row["red_drawn"]*100:.0f}%</td>'
            f'<td>{row["kept"]*100:.0f}%</td><td>{row["kept_stated"]*100:.0f}%</td>'
            f'<td>{row["stated"]}/{row["n"]}</td></tr>')
    body = f'''<!doctype html><meta charset="utf-8"><title>Drawn vs labeled</title>
<style>body{{margin:0;font:15px/1.4 Inter,ui-sans-serif,system-ui;background:#f4f5f6;color:#1c2630}}
main{{max-width:980px;margin:auto;padding:28px 18px}}table{{border-collapse:collapse;width:100%;background:#fff}}
td,th{{border:1px solid #dde2e6;padding:7px 9px;text-align:left}}th{{background:#eef2f5}}</style>
<main><h1>Drawn share vs content kept</h1>
<p>Drawn share is the fraction of the published figure's facts that are carried by a picture, not only a label. The published column is the baseline.</p>
<table><tr><th>Figure</th><th>Published drawn</th><th>Redraw drawn</th><th>Content kept</th><th>Kept, of facts the paper states</th><th>Facts in the paper</th></tr>
{''.join(cards)}</table>
<h2>Program vs judge</h2><pre>{html.escape(json.dumps(program, indent=1)[:4000])}</pre></main>'''
    path = OUT / 'review.html'
    path.write_text(body)
    return path


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    program = program_check()
    rows = []
    extra = []
    baff_pub = ROOT / 'runs/subscription_10/rows' / BAFF / 'reference.png'
    baff_red = ROOT / 'runs/subscription_10/candidates' / BAFF / 'gpt-6.1-sol/s1.png'
    if baff_pub.exists() and baff_red.exists():
        extra.append(BAFF)
    for fig in probe_figs():
        items = items_for(fig['id'])
        brief = (FULL / 'source' / fig['id'] / 'brief.md').read_text()
        pub = ROOT / 'browser' / fig['image']
        red = FULL / 'draw' / fig['id'] / 'redraw.png'
        try:
            pub_how = classify(fig['id'], 'published', pub, items)
            red_how = classify(fig['id'], 'redraw', red, items)
            stated = in_brief(fig['id'], brief, items)
        except RuntimeError as error:
            print('FAIL', fig['id'], error, flush=True)
            continue
        kept = json.loads((FULL / 'cov_full' / fig['id'] / 'report.json').read_text())
        stated_idx = [i for i, flag in enumerate(stated) if flag is True]
        kept_stated = None
        if stated_idx:
            shown = kept['shown']
            pts = {'yes': 1, 'partly': .5, 'no': 0}
            kept_stated = sum(pts.get(shown[i], 0) for i in stated_idx) / len(stated_idx)
        row = {'id': fig['id'], 'pub_drawn': share(pub_how, 'drawn'), 'red_drawn': share(red_how, 'drawn'),
               'kept': kept['share'], 'kept_stated': kept_stated or 0, 'stated': len(stated_idx), 'n': len(items)}
        rows.append(row)
        print(f'{fig["id"][:28]:30} drawn pub {row["pub_drawn"]*100:3.0f} red {row["red_drawn"]*100:3.0f} kept {row["kept"]*100:3.0f} stated {row["stated"]}/{row["n"]}', flush=True)
    if BAFF in extra:
        folder = OUT / 'drawn' / 'baff_facts'
        text, _ = C.call(folder, C.JUDGE, 'medium', 'Return only the JSON object.',
                         'List up to 15 distinct facts this published figure shows: entities, steps, relations, locations, structures. '
                         'Return only JSON: {"items":[{"fact":"..."}]}\n',
                         [baff_pub], timeout=400)
        facts = [{'fact': item['fact']} for item in C.json_from(text).get('items', [])][:15]
        if facts:
            pub_how = classify(BAFF, 'published', baff_pub, facts)
            red_how = classify(BAFF, 'redraw', baff_red, facts)
            row = {'id': BAFF, 'pub_drawn': share(pub_how, 'drawn'), 'red_drawn': share(red_how, 'drawn'),
                   'kept': 0, 'kept_stated': 0, 'stated': 0, 'n': len(facts)}
            rows.append(row)
            print(f'BAFF drawn pub {row["pub_drawn"]*100:.0f} red {row["red_drawn"]*100:.0f}', flush=True)
    C.save(OUT / 'summary.json', rows)
    print('page', page(rows, program))


if __name__ == '__main__':
    main()
