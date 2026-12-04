#!/usr/bin/env python3
"""Free, reference-relative richness proxies for the ten pilot rows. No model calls, no score changes.

Compares each redraw with its published reference on image color variety and, for the redraw only,
SVG element mix. These are proxies for "fewer shapes, fewer colors" and are not validated.
"""
import colorsys
import os
import json
import re
import sys
from collections import Counter
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
RUN = ROOT / 'runs/subscription_10'
OUT = RUN / 'richness_proxies.json'
SAT = float(os.environ.get('SAT', '0.18'))


def color_stats(path, size=400):
    im = Image.open(path).convert('RGB')
    im.thumbnail((size, size))
    px = list(im.get_flattened_data()) if hasattr(im, 'get_flattened_data') else list(im.getdata())
    total = len(px)
    chroma = Counter()
    hues = Counter()
    sat_px = 0
    for r, g, b in px:
        h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        if s > SAT and 0.12 < v < 0.99:
            sat_px += 1
            hues[int(h * 12) % 12] += 1
            chroma[(r >> 5, g >> 5, b >> 5)] += 1
    return {
        'chromatic_share': round(sat_px / total, 4),
        'hue_bins_of_12': sum(1 for n in hues.values() if n >= total * 0.002),
        'distinct_chromatic_colors': sum(1 for n in chroma.values() if n >= total * 0.002),
    }


def svg_mix(path):
    text = Path(path).read_text(errors='ignore')
    tags = Counter(re.findall(r'<(rect|text|path|circle|ellipse|polygon|polyline|line|image|use|g)\b', text))
    fills = set(re.findall(r'fill="(#[0-9a-fA-F]{3,8})"', text)) - {'#fff', '#ffffff', '#FFFFFF', '#000', '#000000'}
    shapes = sum(tags[t] for t in ('path', 'circle', 'ellipse', 'polygon', 'polyline'))
    return {'tags': dict(tags), 'non_rect_shapes': shapes, 'rect': tags['rect'], 'text': tags['text'],
            'distinct_fills': len(fills),
            'shapes_per_text': round(shapes / max(1, tags['text']), 2)}


def main():
    rows = json.loads((RUN / 'index.json').read_text())['rows']
    result = {}
    for row in rows:
        rid = row['row_id']
        ref = color_stats(RUN / 'rows' / rid / 'reference.png')
        cand = color_stats(RUN / 'candidates' / rid / 'gpt-6.1-sol/s1.png')
        mix = svg_mix(RUN / 'candidates' / rid / 'gpt-6.1-sol/s1.svg')
        result[rid] = {'reference': ref, 'candidate': cand, 'candidate_svg': mix,
                       'ratio_hues': round(cand['hue_bins_of_12'] / max(1, ref['hue_bins_of_12']), 2),
                       'ratio_colors': round(cand['distinct_chromatic_colors'] / max(1, ref['distinct_chromatic_colors']), 2),
                       'ratio_chromatic_share': round(cand['chromatic_share'] / max(1e-4, ref['chromatic_share']), 2)}
    OUT.write_text(json.dumps(result, indent=2) + '\n')
    print(f'{"row":22} hues r/c  colors r/c   chrom% r/c    svg: text rect shapes fills')
    for rid, r in result.items():
        s = r['candidate_svg']
        print(f'{rid:22} {r["reference"]["hue_bins_of_12"]:>3}/{r["candidate"]["hue_bins_of_12"]:<3}   '
              f'{r["reference"]["distinct_chromatic_colors"]:>3}/{r["candidate"]["distinct_chromatic_colors"]:<3}    '
              f'{r["reference"]["chromatic_share"]*100:4.1f}/{r["candidate"]["chromatic_share"]*100:4.1f}      '
              f'{s["text"]:>4} {s["rect"]:>4} {s["non_rect_shapes"]:>6} {s["distinct_fills"]:>5}')


if __name__ == '__main__':
    sys.exit(main())
