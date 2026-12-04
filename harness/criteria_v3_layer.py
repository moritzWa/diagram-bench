#!/usr/bin/env python3
"""Does telling the drawer the figure's explanatory layer change the redraw? 5 figures. No score changes.

Same drawer, canvas and brief as runs/criteria_v3_full. The only difference is a required-content block
(runs/criteria_v3_layer/layers.json). Subscription only.
"""
import json
import re
from pathlib import Path

import criteria_v3_compare as C
import criteria_v3_full as X
import criteria_v3_next as N

ROOT = C.ROOT
OUT = ROOT / 'runs/criteria_v3_layer'
FULL = ROOT / 'runs/criteria_v3_full'
LAYERS = json.loads((OUT / 'layers.json').read_text())
IDS = [k for k in LAYERS if not k.startswith('_')]
for module in (C, X, N):
    module.OUT = OUT

BLOCK = (
    'EXPLANATORY LAYER (required content)\n\n'
    'The published figure does more than restate the text. Comparing it with the text of the paper, the points below are '
    'what the figure explains that the text does not state in words, or states only in passing. They are required content of '
    'your figure. Make the figure itself carry these relationships, so a reader who only looks at it understands them. '
    'Do not add anything that these points and the BRIEF do not support.\n\n{items}\n\n'
)


def prompt(fig_id):
    brief = (FULL / 'source' / fig_id / 'brief.md').read_text()
    items = '\n'.join(f'- {item}' for item in LAYERS[fig_id])
    base = X.draw_prompt(brief)
    marker = 'OUTPUT FORMAT (hard requirements)'
    head, tail = base.split(marker, 1)
    return head + BLOCK.format(items=items) + marker + tail


def draw(fig):
    folder = OUT / 'draw' / fig['id']
    svg_path = folder / 'redraw.svg'
    if svg_path.exists() and '<svg' in svg_path.read_text()[:200]:
        return
    text, _ = C.call(folder, C.DRAWER, 'low', prompt(fig['id']), 'Draw the figure. Reply with SVG only.', [], timeout=900)
    svg = C.extract_svg(text)
    if not svg:
        raise RuntimeError('no svg for ' + fig['id'])
    svg_path.write_text(svg)
    print('drew', fig['id'], len(svg), flush=True)


HOW_SYSTEM = (
    'For each numbered statement, say how THIS image conveys it.\n'
    'drawn: a depicted object, structure, spatial arrangement, repeated icon or visual encoding carries it.\n'
    'labeled: only words or text inside boxes state it.\n'
    'missing: the image does not convey it.\n'
    'A plain box of text is labeled even if it is colored. Do not prefer pictures over boxes when the statement is itself about '
    'a sequence or a relationship that a clear diagram of boxes and arrows shows: call that drawn only if the arrangement carries it, '
    'otherwise labeled.\n'
    'Return only JSON: {"how":["drawn","labeled","missing"]} with exactly one entry per statement, in order.\n'
)


def layer_how(fig_id, role, image):
    items = LAYERS[fig_id]
    folder = OUT / 'layer_check' / role / fig_id
    numbered = '\n'.join(f'{i + 1}. {t}' for i, t in enumerate(items))
    text, _ = C.call(folder, C.JUDGE, 'medium', 'STATEMENTS:\n' + numbered + '\nReturn only the JSON.', HOW_SYSTEM, [image], timeout=500)
    how = C.json_from(text).get('how', [])
    if len(how) != len(items):
        raise RuntimeError(f'{fig_id} {role} count')
    C.save(folder / 'report.json', {'how': how})
    return how


def svg_stats(path):
    text = Path(path).read_text()
    texts = re.findall(r'<text\b[^>]*>(.*?)</text>', text, re.S)
    plain = [re.sub(r'<[^>]+>', '', t) for t in texts]
    words = sum(len(t.split()) for t in plain)
    shapes = len(re.findall(r'<(?:path|circle|ellipse|polygon|polyline)\b', text))
    return {'text_elements': len(texts), 'words': words, 'non_rect_shapes': shapes, 'rects': len(re.findall(r'<rect\b', text))}


def frac(how, kind):
    return sum(1 for h in how if h == kind) / max(1, len(how))


def main():
    figs = {f['id']: f for f in C.figures()}
    rows = []
    for fig_id in IDS:
        fig = figs[fig_id]
        row = {'id': fig_id, 'title': fig['title'][:90], 'n_layer': len(LAYERS[fig_id])}
        try:
            draw(fig)
            new_png = OUT / 'draw' / fig_id / 'redraw.png'
            C.render(OUT / 'draw' / fig_id / 'redraw.svg', new_png)
            old_png = FULL / 'draw' / fig_id / 'redraw.png'
            pub = ROOT / 'browser' / fig['image']
            for role, image in (('published', pub), ('previous', old_png), ('layer', new_png)):
                how = layer_how(fig_id, role, image)
                row[role] = {'drawn': frac(how, 'drawn'), 'labeled': frac(how, 'labeled'), 'missing': frac(how, 'missing'), 'how': how}
            row['cov_previous'] = json.loads((FULL / 'cov_full' / fig_id / 'report.json').read_text())['share']
            row['cov_layer'] = X.coverage_fixed(fig, 'layer', new_png)
            items = N.items_for(fig_id)
            N.OUT = OUT
            how_fixed = N.classify(fig_id, 'layer', new_png, items)
            row['drawn_fixed_layer'] = N.share(how_fixed, 'drawn')
            prev = json.loads((ROOT / 'runs/criteria_v3_next/drawn/redraw' / fig_id / 'report.json').read_text())['how']
            row['drawn_fixed_previous'] = N.share(prev, 'drawn')
            row['svg_previous'] = svg_stats(FULL / 'draw' / fig_id / 'redraw.svg')
            row['svg_layer'] = svg_stats(OUT / 'draw' / fig_id / 'redraw.svg')
            print(f'{fig_id[:24]:26} layer drawn pub {row["published"]["drawn"]*100:3.0f} prev {row["previous"]["drawn"]*100:3.0f} new {row["layer"]["drawn"]*100:3.0f}'
                  f' | layer missing prev {row["previous"]["missing"]*100:3.0f} new {row["layer"]["missing"]*100:3.0f}'
                  f' | kept prev {row["cov_previous"]*100:3.0f} new {row["cov_layer"]*100:3.0f}'
                  f' | words prev {row["svg_previous"]["words"]} new {row["svg_layer"]["words"]}', flush=True)
        except (RuntimeError, OSError, ValueError, KeyError) as error:
            row['error'] = str(error)[:160]
            print('FAIL', fig_id, error, flush=True)
        rows.append(row)
    C.save(OUT / 'summary.json', rows)


if __name__ == '__main__':
    main()
