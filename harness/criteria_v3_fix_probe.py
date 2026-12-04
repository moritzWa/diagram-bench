#!/usr/bin/env python3
"""Test two fixes on the 10 published/redraw pairs. Does not change benchmark scores. Subscription only.

F1 coverage: list what the published figure shows, mark each item shown or not in the redraw, count in code.
F2 pairwise: which image alone lets a reader understand how it works, both orders.
"""
import html
import json
import sys
from pathlib import Path
import criteria_v3_compare as C

OLD = C.OUT
OUT = C.ROOT / 'runs/criteria_v3_fix'
C.OUT = OUT


def pair_images(fig):
    return C.ROOT / 'browser' / fig['image'], OLD / 'draw' / fig['id'] / 'redraw.png'


COVER_SYSTEM = (
    'Compare two diagrams. Do not prefer pictures over boxes. A clear boxes-and-arrows diagram counts if it shows the item.\n'
    'List up to 15 distinct facts the PUBLISHED figure shows: entities, steps, relations, locations, structures. Prefer the main ones.\n'
    'For each fact say in_caption (true if the caption states it) and shown_in_redraw (yes, partly, no).\n'
    'Return only JSON: {"items":[{"fact":"...","in_caption":true,"shown_in_redraw":"yes"}]}\n'
)
PAIR_SYSTEM = (
    'Compare two diagrams. Do not prefer pictures over boxes. A clear boxes-and-arrows diagram that explains the steps counts as explaining.\n'
    'Question: which image alone, without its caption, lets a reader understand how the process works and where things happen? '
    'Return only JSON: {"winner":"A","reason":"one sentence"} with winner A, B, or equal.\n'
)


def coverage(fig):
    pub, red = pair_images(fig)
    folder = OUT / 'coverage' / fig['id']
    prompt = ('Image A is the PUBLISHED figure. Image B is the REDRAW.\nCAPTION:\n' + fig.get('caption', '')[:1800] +
              '\nReturn only the JSON object.')
    text, how = C.call(folder, C.JUDGE, 'medium', prompt, COVER_SYSTEM, [pub, red], timeout=500)
    data = C.json_from(text)
    C.save(folder / 'report.json', data)
    return data


def pairwise(fig, swapped):
    pub, red = pair_images(fig)
    name = 'pair_swapped' if swapped else 'pair'
    folder = OUT / name / fig['id']
    images = [red, pub] if swapped else [pub, red]
    text, _ = C.call(folder, C.JUDGE, 'medium', 'Return only the JSON object.', PAIR_SYSTEM, images, timeout=400)
    data = C.json_from(text)
    data['published_is'] = 'B' if swapped else 'A'
    C.save(folder / 'report.json', data)
    return data


def share(items, caption_only=False):
    pool = [i for i in items if (i.get('in_caption') is True or not caption_only)]
    if not pool:
        return None
    score = sum({'yes': 1, 'partly': .5, 'no': 0}.get(i.get('shown_in_redraw'), 0) for i in pool)
    return score / len(pool), len(pool)


def verdict(data):
    won = data.get('winner')
    if won == 'equal':
        return 'equal'
    return 'published' if won == data['published_is'] else 'redraw'


def summarize():
    rows = []
    for fig in C.figures():
        cov = OUT / 'coverage' / fig['id'] / 'report.json'
        p1 = OUT / 'pair' / fig['id'] / 'report.json'
        p2 = OUT / 'pair_swapped' / fig['id'] / 'report.json'
        row = {'id': fig['id'], 'title': fig['title'][:80]}
        if cov.exists():
            items = json.loads(cov.read_text()).get('items', [])
            row['cov_all'] = share(items)
            row['cov_caption'] = share(items, True)
            row['items'] = items
        if p1.exists() and p2.exists():
            a, b = json.loads(p1.read_text()), json.loads(p2.read_text())
            row['pair'] = (verdict(a), verdict(b))
            row['pair_reason'] = a.get('reason', '')
        rows.append(row)
    return rows


def page(rows):
    cards = []
    for row, fig in zip(rows, C.figures()):
        cov_all = row.get('cov_all')
        cov_cap = row.get('cov_caption')
        pair = row.get('pair')
        items = ''.join(
            f'<li>{html.escape(str(i.get("fact", "")))} <b class="{i.get("shown_in_redraw")}">{i.get("shown_in_redraw")}</b>'
            f'{"" if i.get("in_caption") else " <span class=muted>(figure only)</span>"}</li>' for i in row.get('items', []))
        cards.append(f'''<article><h2>{html.escape(row["title"])}</h2>
<div class="pair"><img src="../../browser/{fig["image"]}" alt=""><img src="../criteria_v3_compare/draw/{fig["id"]}/redraw.png" alt=""></div>
<p><b>Content the redraw keeps:</b> {f"{cov_all[0]*100:.0f}% of {cov_all[1]} things the published figure shows" if cov_all else "n/a"}
{f"; {cov_cap[0]*100:.0f}% of the {cov_cap[1]} that the caption states" if cov_cap else ""}.</p>
<p><b>Which explains more on its own (both orders):</b> {pair[0]} / {pair[1]}</p>
<details><summary>Items</summary><ul>{items}</ul></details></article>''' if pair else f'<article><h2>{html.escape(row["title"])}</h2><p>incomplete</p></article>')
    path = OUT / 'summary.html'
    path.write_text('''<!doctype html><meta charset="utf-8"><title>Fix probe</title>
<style>body{margin:0;font:15px/1.4 Inter,ui-sans-serif,system-ui;background:#f4f5f6;color:#1c2630}main{max-width:1300px;margin:auto;padding:24px 18px 80px}
article{background:#fff;border:1px solid #dde2e6;border-radius:12px;padding:12px 16px;margin:14px 0}.pair{display:grid;grid-template-columns:1fr 1fr;gap:12px}
img{width:100%;max-height:420px;object-fit:contain;border:1px solid #e6eaee;background:#fafafa}.yes{color:#1d7a32}.no{color:#a12622}.partly{color:#8a5a0a}.muted{color:#667;font-size:13px}</style>
<main><h1>Two fixes, tested on the ten pairs</h1>
<p>Left is the published figure, right is the caption-only redraw. No scores change.</p>''' + ''.join(cards) + '</main>')
    return path


def main():
    for fig in C.figures():
        try:
            coverage(fig)
            for swapped in (False, True):
                pairwise(fig, swapped)
            print('done', fig['id'], flush=True)
        except RuntimeError as error:
            print('FAIL', fig['id'], error, flush=True)
    rows = summarize()
    for row in rows:
        a, c = row.get('cov_all'), row.get('cov_caption')
        print(f'{row["id"][:28]:30} keeps {a[0]*100 if a else -1:4.0f}% of figure, {c[0]*100 if c else -1:4.0f}% of caption | explains more: {row.get("pair")}')
    print('page', page(rows))


if __name__ == '__main__':
    main()
