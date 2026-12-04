#!/usr/bin/env python3
"""Hint lists for all frozen rows. No scoring, no model comparison. Subscription only.

usage (needs bs4, lxml, playwright):
  hints_v5.py plan                      copy existing briefs, write batches of 6 rows
  hints_v5.py briefs --shard S --of N   build missing full-paper briefs for batches with index % N == S
  hints_v5.py check                     validate written hint lists, write report.json
  hints_v5.py freeze                    write hints_all.json and MANIFEST.json

Briefs use the same builder as the redraw tests (criteria_v3_full.build_brief): abstract, caption, sections that cite
the figure, plus the sections a model picks as needed. Transport errors are archived and retried.
"""
import argparse
import hashlib
import json
import re
import shutil
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import criteria_v3_batch as BT  # patches C.call with the retry wrapper
import criteria_v3_compare as C
import criteria_v3_full as X

ROOT = C.ROOT
H = ROOT / 'runs/hints_v5'
C.OUT = H
X.OUT = H
PER_BATCH = 6
NO_PAPER_TEXT = ('azure-arch', 'ntrs')
OLD_BRIEFS = [
    lambda i: ROOT / 'runs/subscription_10/rows' / i / 'brief.md',
    lambda i: ROOT / 'runs/criteria_v3_full/source' / i / 'brief.md',
    lambda i: ROOT / 'runs/criteria_v3_batch/source' / i / 'brief.md',
]
LAYOUT = re.compile(
    r'\b(panels?|columns?|rows?|top|bottom|left|right|boxe?s?|arrows?|icons?|colou?rs?|colou?red|dashed|dotted|legend|'
    r'drawn|depicted|schematic|layout|inset|blue|orange|red|green|purple|yellow|shown as|shown in|shown by)\b', re.I)
SOURCE_FILES = [
    'harness/hints_v5.py', 'prompts/hint_extraction.md', 'harness/criteria_v3_full.py', 'harness/pilot_sources.py',
]


def frozen():
    return json.loads((ROOT / 'browser/frozen_selection.json').read_text())['figures']


def brief_path(fig_id):
    return H / 'source' / fig_id / 'brief.md'


def strip_markers(text):
    return text.replace('<!-- BRIEF START -->\n', '').replace('<!-- BRIEF END -->\n', '')


def plan():
    H.mkdir(parents=True, exist_ok=True)
    rows, copied = [], 0
    for fig in frozen():
        i = fig['id']
        target = brief_path(i)
        origin = None
        for build in OLD_BRIEFS:
            if build(i).exists():
                origin = build(i)
                break
        if origin and not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(strip_markers(origin.read_text()))
            copied += 1
        image = ROOT / 'browser' / fig['image']
        rows.append({'id': i, 'source': fig['source'], 'field': fig['field'], 'image': str(image),
                     'image_ok': image.exists() and 'thumb' not in image.name,
                     'brief': str(target), 'out': str(H / 'hints' / f'{i}.json'),
                     'no_paper_text': fig['source'] in NO_PAPER_TEXT})
    work = [r for r in rows if not r['no_paper_text']]
    batches = [work[k:k + PER_BATCH] for k in range(0, len(work), PER_BATCH)]
    (H / 'batches').mkdir(exist_ok=True)
    for n, rs in enumerate(batches, 1):
        (H / 'batches' / f'batch_{n:03d}.json').write_text(json.dumps({'batch': n, 'rows': rs}, indent=1) + '\n')
    (H / 'rows.json').write_text(json.dumps(rows, indent=1) + '\n')
    print(f'rows {len(rows)} copied existing briefs {copied} batches {len(batches)} no-paper-text {sum(r["no_paper_text"] for r in rows)}'
          f' image problems {[r["id"] for r in rows if not r["image_ok"]]}')


def build_one(fig):
    brief, n = X.build_brief(fig)
    return len(brief), n


def briefs(shard, of):
    by_id = {f['id']: f for f in frozen()}
    log = H / 'brief_status.jsonl'
    for path in sorted((H / 'batches').glob('batch_*.json')):
        spec = json.loads(path.read_text())
        if (spec['batch'] - 1) % of != shard:
            continue
        for row in spec['rows']:
            i = row['id']
            if brief_path(i).exists():
                continue
            t0 = time.time()
            transient = ('Errno 51', 'Errno 8', 'Errno 54', 'timed out', 'HTTP Error 500', 'HTTP Error 502', 'HTTP Error 503', 'Cannot verify')
            for attempt in range(12):
                try:
                    chars, n = build_one(by_id[i])
                    status = {'id': i, 'ok': True, 'chars': chars, 'sections': n}
                    break
                except Exception as error:
                    status = {'id': i, 'ok': False, 'error': str(error)[:200]}
                    if any(t in str(error) for t in transient) and attempt < 11:
                        time.sleep(60)
                        continue
                    break
            status['seconds'] = round(time.time() - t0)
            with log.open('a') as handle:
                handle.write(json.dumps(status) + '\n')
            print(spec['batch'], status, flush=True)


def words(text):
    return set(re.findall(r'\w+', text.lower()))


def arxiv_best_number(fig, raw):
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(raw, 'html.parser')
    cap = words(fig['caption'])
    best, best_score = None, -1
    for node in soup.select('figure.ltx_figure'):
        label, caption = node.select_one('.ltx_tag_figure'), node.find('figcaption')
        number = re.search(r'(\d+)', label.get_text()) if label else None
        if not number or not caption:
            continue
        score = len(cap & words(caption.get_text(' '))) / max(1, len(cap))
        if score > best_score:
            best, best_score = int(number.group(1)), score
    return best, best_score


def fetch_text(url, tries=3):
    last = None
    for _ in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'diagram-bench research'})
            with urllib.request.urlopen(req, timeout=120) as response:
                return response.read(15_000_001)
        except Exception as error:
            last = error
            time.sleep(8)
    raise RuntimeError(str(last)[:100])


def thin_brief(fig):
    abstract = ''
    try:
        if fig['source'] == 'arxiv':
            xml = fetch_text('http://export.arxiv.org/api/query?id_list=' + fig['arxiv_id']).decode('utf8', 'ignore')
            m = re.search(r'<summary>(.*?)</summary>', xml, re.S)
            abstract = ' '.join(m.group(1).split()) if m else ''
        else:
            raw = (H / 'source' / fig['id'] / 'source.xml')
            if not raw.exists():
                raw = ROOT / 'runs/criteria_v3_next/fig_audit' / (fig['pmcid'] + '.xml')
            from bs4 import BeautifulSoup
            node = BeautifulSoup(raw.read_bytes(), 'xml').find('abstract') if raw.exists() else None
            abstract = ' '.join(node.get_text(' ').split()) if node else ''
    except Exception:
        abstract = ''
    text = ('## Abstract\n\n' + abstract + '\n\n' if abstract else '') + '## Caption of the target figure\n\n' + fig['caption'] + '\n'
    target = brief_path(fig['id'])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text)
    return len(text), bool(abstract)


def retry():
    by_id = {f['id']: f for f in frozen()}
    last = {}
    for line in (H / 'brief_status.jsonl').read_text().splitlines():
        r = json.loads(line)
        last[r['id']] = r
    failed = [i for i, r in last.items() if not r['ok'] and not brief_path(i).exists()]
    log = H / 'brief_status.jsonl'
    for i in failed:
        fig = dict(by_id[i])
        folder = H / 'source' / i
        folder.mkdir(parents=True, exist_ok=True)
        note, how = '', None
        try:
            if fig['source'] == 'pmc':
                cache = ROOT / 'runs/criteria_v3_next/fig_audit' / (fig['pmcid'] + '.xml')
                if cache.exists() and not (folder / 'source.xml').exists():
                    shutil.copy(cache, folder / 'source.xml')
            else:
                raw = folder / 'source.html'
                if not raw.exists():
                    raw.write_bytes(fetch_text(f'https://arxiv.org/html/{fig["arxiv_id"]}'))
                number, score = arxiv_best_number(fig, raw.read_bytes())
                if number is not None and score >= .65:
                    fig['fig_no'] = number
            chars, n = build_one(fig)
            how = 'full'
        except Exception as error:
            note = str(error)[:120]
        if how is None:
            chars, has_abs = thin_brief(by_id[i])
            how = 'thin' if has_abs else 'thin_no_abstract'
        status = {'id': i, 'ok': True, 'retry': True, 'brief': how, 'chars': chars, 'first_error': note}
        with log.open('a') as handle:
            handle.write(json.dumps(status) + '\n')
        print(status, flush=True)


def check():
    problems, ok, counts = [], 0, []
    for path in sorted((H / 'hints').glob('*.json')):
        row = {'id': path.stem, 'issues': []}
        try:
            data = json.loads(path.read_text())
        except json.JSONDecodeError as error:
            row['issues'].append('bad json: ' + str(error)[:60])
            problems.append(row)
            continue
        if data.get('figure_id') != path.stem:
            row['issues'].append('figure_id mismatch')
        points = data.get('points')
        if not isinstance(points, list):
            row['issues'].append('points not a list')
            problems.append(row)
            continue
        if len(points) > 5:
            row['issues'].append(f'{len(points)} points')
        if not points and not str(data.get('note', '')).strip():
            row['issues'].append('no points and no note')
        for n, p in enumerate(points, 1):
            text = p.get('point', '') if isinstance(p, dict) else ''
            if not text:
                row['issues'].append(f'point {n} empty')
                continue
            if p.get('in_text') not in ('not at all', 'in passing'):
                row['issues'].append(f'point {n} in_text={p.get("in_text")}')
            words = len(text.split())
            if words > 30:
                row['issues'].append(f'point {n} {words} words')
            hit = sorted({m.group(0).lower() for m in LAYOUT.finditer(text)})
            if hit:
                row['issues'].append(f'point {n} layout words: ' + ','.join(hit))
        counts.append(len(points))
        if row['issues']:
            problems.append(row)
        else:
            ok += 1
    report = {'lists': len(counts), 'clean': ok, 'with_issues': len(problems),
              'points_per_list': {str(k): counts.count(k) for k in sorted(set(counts))}, 'problems': problems}
    (H / 'report.json').write_text(json.dumps(report, indent=1) + '\n')
    print(json.dumps({k: v for k, v in report.items() if k != 'problems'}), flush=True)
    for row in problems[:60]:
        print(row['id'], '; '.join(row['issues']))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def freeze():
    rows = json.loads((H / 'rows.json').read_text())
    allhints, missing = {}, []
    for row in rows:
        p = Path(row['out'])
        if p.exists():
            data = json.loads(p.read_text())
            allhints[row['id']] = [x['point'] for x in data.get('points', [])]
        elif not row['no_paper_text']:
            missing.append(row['id'])
    (H / 'hints_all.json').write_text(json.dumps(allhints, indent=1, ensure_ascii=False) + '\n')
    manifest = {
        'frozen_at': datetime.now(timezone.utc).isoformat(),
        'rule': 'Every model under test gets the same list for the same figure, verbatim. Lists are never edited per model.',
        'writer': 'Claude subagents (blind: image + paper text only), prompt prompts/hint_extraction.md v5',
        'prompt_sha256': sha(ROOT / 'prompts/hint_extraction.md'),
        'hints_all_sha256': sha(H / 'hints_all.json'),
        'rows': len(rows), 'with_hint_file': len(allhints), 'empty_lists': sum(1 for v in allhints.values() if not v),
        'missing_hint_file': missing,
        'no_paper_text': [r['id'] for r in rows if r['no_paper_text']],
    }
    (H / 'MANIFEST.json').write_text(json.dumps(manifest, indent=1) + '\n')
    print(json.dumps(manifest, indent=1)[:1500])


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('command', choices=('plan', 'briefs', 'retry', 'check', 'freeze'))
    ap.add_argument('--shard', type=int, default=0)
    ap.add_argument('--of', type=int, default=1)
    args = ap.parse_args()
    {'plan': plan, 'check': check, 'freeze': freeze, 'retry': retry}.get(args.command, lambda: briefs(args.shard, args.of))()
