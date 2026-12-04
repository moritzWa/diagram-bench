#!/usr/bin/env python3
"""Redraw the probe figures from FULL-PAPER briefs, then score with coverage + pairwise + defect flags.

Same drawer, same canvas and same fixed coverage item lists as the caption-only run, so only the source differs.
Briefs are deterministic (abstract, caption, sections that cite the figure; Introduction/Results/Discussion
paragraph-only), without the model "needed sections" pass the pilot used. Not a rescore. Subscription only.
"""
import html
import json
import re
import sys
import urllib.request
from pathlib import Path

import criteria_v3_compare as C
import criteria_v3_fix_probe as F
import pilot_sources as P
import judge as J
from bs4 import BeautifulSoup

ROOT = C.ROOT
OUT = ROOT / 'runs/criteria_v3_full'
OLD_FIX = ROOT / 'runs/criteria_v3_fix'
OLD_CMP = ROOT / 'runs/criteria_v3_compare'
C.OUT = OUT
SKIP = ('azure-arch',)  # a docs page whose caption is a tab link, no paper text


def ids():
    return [f for f in C.figures() if not f['id'].startswith(SKIP)]


def build_brief(fig):
    folder = OUT / 'source' / fig['id']
    folder.mkdir(parents=True, exist_ok=True)
    url = (f'https://www.ebi.ac.uk/europepmc/webservices/rest/{fig["pmcid"]}/fullTextXML'
           if fig['source'] == 'pmc' else f'https://arxiv.org/html/{fig["arxiv_id"]}')
    raw = folder / ('source.xml' if fig['source'] == 'pmc' else 'source.html')
    if not raw.exists():
        req = urllib.request.Request(url, headers={'User-Agent': 'diagram-bench research pilot'})
        with urllib.request.urlopen(req, timeout=60) as response:
            data = response.read(15_000_001)
        if len(data) > 15_000_000:
            raise ValueError('source too large')
        raw.write_bytes(data)
    data = raw.read_bytes()
    if fig['source'] == 'pmc':
        soup = BeautifulSoup(data, 'xml')
        for f in soup.find_all('fig'):
            if not f.find('label'):
                f.decompose()
        data = str(soup).encode()
    number = fig['fig_no']
    if fig['source'] == 'pmc':
        # The frozen fig_no can count an unlabeled graphical abstract. Match the labeled figure by caption.
        best, best_score = number, -1
        cap = set(re.findall(r'\w+', fig['caption'].lower()))
        for f in BeautifulSoup(data, 'xml').find_all('fig'):
            label = f.find('label')
            caption = f.find('caption')
            match = re.search(r'(\d+)', label.get_text()) if label else None
            if not match or not caption:
                continue
            words = set(re.findall(r'\w+', caption.get_text(' ').lower()))
            score = len(cap & words) / max(1, len(cap))
            if score > best_score:
                best, best_score = int(match.group(1)), score
        number = best
    paper = P.article(data, fig['source'], number)
    cap_words = set(re.findall(r'\w+', fig['caption'].lower()))
    got_words = set(re.findall(r'\w+', paper['caption'].lower()))
    overlap = len(cap_words & got_words) / max(1, len(cap_words))
    if overlap < .65:
        raise ValueError(f'caption mismatch {overlap:.2f}')
    selected = P.cited_sections(paper, number)
    # Same "needed sections" pass the pilot used, so the brief holds what the figure takes from the paper.
    md = (ROOT / 'prompts/rubric_writer.md').read_text()
    pass1 = md.split('## Pass 2: rubric pass', 1)[0]
    system1 = J.md_block(pass1.replace('### System prompt', '## System prompt'), 'System prompt', 'text')
    prompt = system1 + '\n\ndiagram_id: ' + fig['id'] + '\nSELECTED: ' + json.dumps(selected) + '\nPAPER:\n'
    prompt += '## Abstract\n' + paper['abstract'] + '\n## Target caption\n' + paper['caption']
    for sec in paper['sections']:
        prompt += '\n## ' + sec['section'] + '\n' + '\n\n'.join(f'[{i}] {p}' for i, p in enumerate(sec['paragraphs'], 1))
    prompt += '\nReturn JSON only. Section names must include their S-number identifiers. ORIGINAL is attached.'
    ref = ROOT / 'browser' / fig['image']
    text, _ = C.call(folder, C.DRAWER, 'low', prompt, 'Follow the instructions in the message.', [ref], timeout=900)
    needed = C.json_from(text)
    valid, dropped_entries = [], 0
    for entry in needed.get('needed_sections', []):
        try:
            P.build(paper, {}, [entry])
            valid.append(entry)
        except (ValueError, KeyError, TypeError):
            dropped_entries += 1
    brief = P.build(paper, selected, valid)
    (folder / 'brief.md').write_text(brief)
    if dropped_entries:
        print('  dropped', dropped_entries, 'invalid needed-section entries for', fig['id'], flush=True)
    return brief, len(selected) + len(valid)


def task_template():
    text = (ROOT / 'prompts/generation_task.md').read_text()
    block = text.split('## Track A (blind, single shot): user message', 1)[1].split('```text', 1)[1].split('```', 1)[0]
    return block.strip('\n')


def draw_prompt(brief):
    return (task_template().replace('{{BRIEF}}', brief.strip()).replace('{{CANVAS_W}}', '1600')
            .replace('{{CANVAS_H}}', '1200').replace('{{FLOOR_PX}}', '16').replace('{{SUB_FLOOR_PX}}', '11'))


def draw(fig, brief):
    folder = OUT / 'draw' / fig['id']
    svg_path = folder / 'redraw.svg'
    if svg_path.exists() and '<svg' in svg_path.read_text()[:200]:
        return 'skipped'
    text, _ = C.call(folder, C.DRAWER, 'low', draw_prompt(brief), 'Draw the figure. Reply with SVG only.', [], timeout=900)
    svg = C.extract_svg(text)
    if not svg:
        raise RuntimeError('no svg for ' + fig['id'])
    svg_path.write_text(svg)
    print('drew', fig['id'], len(brief), 'brief chars', len(svg), 'svg chars', flush=True)
    return 'called'


FIXED_SYSTEM = (
    'Judge one redraw against a fixed list of facts that a published figure shows. Do not prefer pictures over boxes. '
    'A clear labeled box or arrow that states the fact counts as showing it.\n'
    'For each numbered fact say shown: yes, partly, or no, in the image you are given.\n'
    'Return only JSON: {"shown":["yes","no",...]} with exactly one entry per fact, in order.\n'
)


def fixed_items(fig):
    path = OLD_FIX / 'coverage' / fig['id'] / 'report.json'
    return json.loads(path.read_text())['items']


def coverage_fixed(fig, role, png):
    items = fixed_items(fig)
    numbered = '\n'.join(f'{i + 1}. {item["fact"]}' for i, item in enumerate(items))
    folder = OUT / ('cov_' + role) / fig['id']
    text, _ = C.call(folder, C.JUDGE, 'medium', 'FACTS:\n' + numbered + '\nReturn only the JSON object.', FIXED_SYSTEM, [png], timeout=500)
    shown = C.json_from(text).get('shown', [])
    if len(shown) != len(items):
        raise RuntimeError('wrong item count for ' + fig['id'])
    pts = {'yes': 1, 'partly': .5, 'no': 0}
    score = sum(pts.get(s, 0) for s in shown) / len(items)
    cap = [pts.get(s, 0) for s, it in zip(shown, items) if it.get('in_caption') is True]
    C.save(folder / 'report.json', {'shown': shown, 'share': score, 'share_caption': sum(cap) / len(cap) if cap else None})
    return score


def pair(fig, png, swapped):
    pub = ROOT / 'browser' / fig['image']
    folder = OUT / ('pair_swapped' if swapped else 'pair') / fig['id']
    images = [png, pub] if swapped else [pub, png]
    text, _ = C.call(folder, C.JUDGE, 'medium', 'Return only the JSON object.', F.PAIR_SYSTEM, images, timeout=400)
    data = C.json_from(text)
    data['published_is'] = 'B' if swapped else 'A'
    C.save(folder / 'report.json', data)
    return F.verdict(data)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for fig in ids():
        row = {'id': fig['id'], 'title': fig['title'][:90]}
        try:
            brief, nsec = build_brief(fig)
            row['brief_chars'], row['sections'] = len(brief), nsec
            draw(fig, brief)
            png = OUT / 'draw' / fig['id'] / 'redraw.png'
            C.render(OUT / 'draw' / fig['id'] / 'redraw.svg', png)
            row['cov_full'] = coverage_fixed(fig, 'full', png)
            old_png = OLD_CMP / 'draw' / fig['id'] / 'redraw.png'
            row['cov_caption'] = coverage_fixed(fig, 'caption', old_png)
            row['pair'] = (pair(fig, png, False), pair(fig, png, True))
            C.score(fig, 'generated', png)
            print('done', fig['id'], flush=True)
        except (RuntimeError, ValueError, OSError) as error:
            row['error'] = str(error)[:160]
            print('FAIL', fig['id'], error, flush=True)
        rows.append(row)
    C.save(OUT / 'summary.json', rows)
    for row in rows:
        if 'error' in row:
            print(f'{row["id"][:28]:30} ERROR {row["error"]}')
            continue
        print(f'{row["id"][:28]:30} brief {row["brief_chars"]:6d} chars  keeps: caption-only {row["cov_caption"]*100:3.0f}%  full-paper {row["cov_full"]*100:3.0f}%  explains more: {row["pair"]}')


if __name__ == '__main__':
    main()
