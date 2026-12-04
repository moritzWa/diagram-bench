#!/usr/bin/env python3
"""Twenty new figures through the explanatory-layer pipeline. No score changes. Subscription only.

usage (needs bs4, lxml, playwright):
  criteria_v3_batch.py prep       select figures and build full-paper briefs (writes ids.json)
  criteria_v3_batch.py baselines  draw no-layer baselines from the briefs
  criteria_v3_batch.py run    layered redraw from subagent-written layers, repair pass, checks, review page
Extraction (subagents) happens between the two steps and writes runs/criteria_v3_batch/layers/<id>.json.
Transport errors (provider.transport, ECONNRESET, WebSocket) are archived and retried once.
"""
import html
import json
import random
import sys
import time
from pathlib import Path

import criteria_v3_compare as C
import criteria_v3_full as X
import criteria_v3_repair as R2
import criteria_v3_layer as L

ROOT = C.ROOT
BATCH = ROOT / 'runs/criteria_v3_batch'
SEED = 20261120
N_PMC, N_ARXIV, SPARE = 10, 10, 2
for module in (C, X, R2, L):
    module.OUT = BATCH

_orig_call = C.call
TRANSPORT = ('provider.transport', 'ECONNRESET', 'WebSocket closed')


def call2(folder, model, effort, prompt, system, images, timeout=700):
    folder = Path(folder)
    for attempt in range(3):
        try:
            return _orig_call(folder, model, effort, prompt, system, images, timeout)
        except RuntimeError as error:
            receipt = folder / 'receipt.json'
            text = str(error)
            body = receipt.read_text() if receipt.exists() else ''
            if 'Cannot verify' in text and attempt < 2:
                time.sleep(30)
                continue
            if any(t in body for t in TRANSPORT) and attempt < 2:
                archive = folder / 'amendments'
                archive.mkdir(exist_ok=True)
                receipt.rename(archive / f'receipt.transport.{int(time.time())}.json')
                time.sleep(10)
                continue
            raise


C.call = call2


def select():
    frozen = json.loads((ROOT / 'browser/frozen_selection.json').read_text())['figures']
    used = set(C.ids()) | {r['row_id'] for r in json.loads((ROOT / 'runs/subscription_10/index.json').read_text())['rows']}
    pool = []
    for fig in frozen:
        if fig['id'] in used or fig['source'] not in ('pmc', 'arxiv') or fig.get('photographic_share', 0) >= .3:
            continue
        path = ROOT / 'browser' / fig['image']
        if not path.exists() or path.stat().st_size > 4_000_000 or 'thumb' in path.name:
            continue
        pool.append(fig)
    rng = random.Random(SEED)
    picked = []
    for source, count in (('pmc', N_PMC + SPARE), ('arxiv', N_ARXIV + SPARE)):
        by_field = {}
        for fig in pool:
            if fig['source'] == source:
                by_field.setdefault(fig['field'], []).append(fig)
        fields = sorted(by_field)
        rng.shuffle(fields)
        for field in fields[:count]:
            picked.append(rng.choice(by_field[field]))
    return picked


def load_ids():
    return json.loads((BATCH / 'ids.json').read_text())


def figs_by_id():
    frozen = {f['id']: f for f in json.loads((ROOT / 'browser/frozen_selection.json').read_text())['figures']}
    return [frozen[r['id']] for r in load_ids()]


def prep():
    BATCH.mkdir(parents=True, exist_ok=True)
    ids_path = BATCH / 'ids.json'
    candidates = select() if not ids_path.exists() else None
    good = []
    if candidates is not None:
        by_source = {'pmc': [], 'arxiv': []}
        for fig in candidates:
            try:
                brief, n = X.build_brief(fig)
                by_source[fig['source']].append(fig)
                print('brief', fig['id'], len(brief), 'chars', flush=True)
            except (RuntimeError, ValueError, OSError, KeyError) as error:
                print('BRIEF FAIL', fig['id'], str(error)[:120], flush=True)
        for source, count in (('pmc', N_PMC), ('arxiv', N_ARXIV)):
            good += by_source[source][:count]
        C.save(ids_path, [{'id': f['id'], 'field': f['field'], 'source': f['source'], 'image': f['image'], 'title': f['title'][:110]} for f in good])
    print('briefs done', len(load_ids()), 'figures')


def baselines():
    figs = figs_by_id()
    for fig in figs:
        try:
            brief = (BATCH / 'source' / fig['id'] / 'brief.md').read_text()
            X.draw(fig, brief)
            C.render(BATCH / 'draw' / fig['id'] / 'redraw.svg', BATCH / 'draw' / fig['id'] / 'redraw.png')
        except (RuntimeError, ValueError, OSError) as error:
            print('BASELINE FAIL', fig['id'], str(error)[:120], flush=True)
    print('baselines done', len(figs), 'figures')


def layer_points(fig_id):
    path = BATCH / 'layers' / f'{fig_id}.json'
    if not path.exists():
        return None
    return [p['point'] for p in json.loads(path.read_text())['points']]


def layered_prompt(fig_id, points):
    brief = (BATCH / 'source' / fig_id / 'brief.md').read_text()
    base = X.draw_prompt(brief)
    marker = 'OUTPUT FORMAT (hard requirements)'
    head, tail = base.split(marker, 1)
    items = '\n'.join(f'- {p}' for p in points)
    return head + L.BLOCK.format(items=items) + marker + tail


def check_layer(fig_id, role, points, image):
    folder = BATCH / 'check' / role / fig_id
    numbered = '\n'.join(f'{i + 1}. {t}' for i, t in enumerate(points))
    text, _ = C.call(folder, C.JUDGE, 'medium', 'STATEMENTS:\n' + numbered + '\nReturn only the JSON.', L.HOW_SYSTEM, [image], timeout=500)
    how = C.json_from(text).get('how', [])
    if len(how) != len(points):
        raise RuntimeError(f'{fig_id} {role} count')
    C.save(folder / 'report.json', {'how': how})
    return sum(1 for h in how if h == 'drawn') / len(how)


def run():
    rows = []
    for fig in figs_by_id():
        fid = fig['id']
        row = {'id': fid, 'field': fig['field'], 'source': fig['source'], 'title': fig['title'][:100]}
        points = layer_points(fid)
        if points is None:
            row['error'] = 'no layer file'
            rows.append(row)
            continue
        try:
            base_svg = BATCH / 'draw' / fid / 'redraw.svg'
            base_png = BATCH / 'draw' / fid / 'redraw.png'
            pub = ROOT / 'browser' / fig['image']
            lay_dir = BATCH / 'draw_layer' / fid
            lay_svg = lay_dir / 'redraw.svg'
            if not (lay_svg.exists() and '<svg' in lay_svg.read_text()[:200]):
                text, _ = C.call(lay_dir, C.DRAWER, 'low', layered_prompt(fid, points), 'Draw the figure. Reply with SVG only.', [], timeout=900)
                svg = C.extract_svg(text)
                if not svg:
                    raise RuntimeError('no svg (layered)')
                lay_svg.write_text(svg)
            C.render(lay_svg, lay_dir / 'redraw.png')
            rep_dir = BATCH / 'draw_repaired' / fid
            rep_svg = rep_dir / 'redraw.svg'
            before_layer = R2.findings_for(lay_svg)
            if not (rep_svg.exists() and '<svg' in rep_svg.read_text()[:200]):
                text, _ = C.call(rep_dir, C.DRAWER, 'low', R2.repair_prompt(lay_svg.read_text(), before_layer), R2.SYSTEM, [], timeout=900)
                svg = C.extract_svg(text)
                if not svg:
                    raise RuntimeError('no svg (repair)')
                rep_svg.write_text(svg)
            C.render(rep_svg, rep_dir / 'redraw.png')
            row['collisions'] = {'baseline': len(R2.findings_for(base_svg)), 'layered': len(before_layer), 'repaired': len(R2.findings_for(rep_svg))}
            row['words'] = {'baseline': L.svg_stats(base_svg)['words'], 'repaired': L.svg_stats(rep_svg)['words']}
            row['n_points'] = len(points)
            row['layer_drawn'] = {'published': check_layer(fid, 'published', points, pub),
                                  'baseline': check_layer(fid, 'baseline', points, base_png),
                                  'repaired': check_layer(fid, 'repaired', points, rep_dir / 'redraw.png')}
            print(f'{fid[:26]:28} {fig["field"][:14]:14} drawn pub {row["layer_drawn"]["published"]*100:3.0f} base {row["layer_drawn"]["baseline"]*100:3.0f} new {row["layer_drawn"]["repaired"]*100:3.0f}'
                  f' | collisions base {row["collisions"]["baseline"]:2} layered {row["collisions"]["layered"]:2} repaired {row["collisions"]["repaired"]:2}'
                  f' | words {row["words"]["baseline"]} -> {row["words"]["repaired"]}', flush=True)
        except (RuntimeError, OSError, ValueError, KeyError) as error:
            row['error'] = str(error)[:160]
            print('FAIL', fid, error, flush=True)
        rows.append(row)
        C.save(BATCH / 'summary.json', rows)
    page(rows)


def esc(value):
    return html.escape(str(value), quote=True)


def page(rows):
    cards = []
    for row in rows:
        if 'error' in row:
            cards.append(f'<article><h2>{esc(row["title"])}</h2><p>not completed: {esc(row["error"])}</p></article>')
            continue
        fid = row['id']
        fig = next(f for f in load_ids() if f['id'] == fid)
        pts = layer_points(fid) or []
        cards.append(f'''<article><h2>{esc(row["title"])}</h2><p class="m">{esc(row["field"])} ({esc(row["source"])})</p>
<div class="three"><figure><img src="../../browser/{esc(fig["image"])}"><figcaption>Published</figcaption></figure>
<figure><img src="draw/{fid}/redraw.png"><figcaption>Redraw from the paper text (no layer)</figcaption></figure>
<figure><img src="draw_repaired/{fid}/redraw.png"><figcaption>Redraw with the layer, after one repair pass</figcaption></figure></div>
<p>Layer points drawn (judge): published {row["layer_drawn"]["published"]*100:.0f}%, no layer {row["layer_drawn"]["baseline"]*100:.0f}%, with layer {row["layer_drawn"]["repaired"]*100:.0f}%.
Overlaps found by program: no layer {row["collisions"]["baseline"]}, with layer {row["collisions"]["layered"]} before repair, {row["collisions"]["repaired"]} after. Words: {row["words"]["baseline"]} to {row["words"]["repaired"]}.</p>
<details><summary>The {len(pts)} points the layer gave the drawer</summary><ul>{"".join(f"<li>{esc(p)}</li>" for p in pts)}</ul></details></article>''')
    done = [r for r in rows if 'error' not in r]
    def med(vals):
        vals = sorted(vals)
        return vals[len(vals) // 2] if vals else 0
    summary = ''
    if done:
        summary = (f'<p><b>{len(done)} of {len(rows)} figures completed.</b> Median layer points drawn: no layer {med([r["layer_drawn"]["baseline"] for r in done])*100:.0f}%, '
                   f'with layer {med([r["layer_drawn"]["repaired"] for r in done])*100:.0f}% (published {med([r["layer_drawn"]["published"] for r in done])*100:.0f}%). '
                   f'Median overlaps: no layer {med([r["collisions"]["baseline"] for r in done])}, with layer before repair {med([r["collisions"]["layered"] for r in done])}, after repair {med([r["collisions"]["repaired"] for r in done])}.</p>')
    (BATCH / 'review.html').write_text(f'''<!doctype html><meta charset="utf-8"><title>Twenty new figures</title>
<style>body{{margin:0;font:15px/1.4 Inter,ui-sans-serif,system-ui;background:#f4f5f6;color:#1c2630}}main{{max-width:1600px;margin:auto;padding:24px 18px 80px}}
article{{background:#fff;border:1px solid #dde2e6;border-radius:12px;padding:12px 16px;margin:14px 0}}.three{{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}}
img{{width:100%;max-height:520px;object-fit:contain;border:1px solid #e6eaee;background:#fafafa}}figcaption,.m{{color:#5e6c76;font-size:13px}}h2{{font-size:17px;margin:4px 0}}li{{font-size:13px}}</style>
<main><h1>Twenty new figures, same pipeline</h1><p>Figures were picked at random across fields, not for richness. Nothing here changes a score.</p>{summary}{"".join(cards)}</main>''')
    print('page', BATCH / 'review.html')


if __name__ == '__main__':
    command = sys.argv[1] if len(sys.argv) > 1 else 'prep'
    {'prep': prep, 'baselines': baselines, 'run': run}[command]() if command != 'page' else page(json.loads((BATCH / 'summary.json').read_text()))
