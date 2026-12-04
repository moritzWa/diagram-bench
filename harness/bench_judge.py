#!/usr/bin/env python3
"""Count how many of a row's scoring facts each drawing keeps. Subscription only (ChatGPT). Resumable.

usage: bench_judge.py --candidates openai__gpt-6.2-sol openai__gpt-6.2-astra original [--limit N] [--workers 2]
The judge sees only one image (neutral file name) and the numbered facts, never the model name, the brief or the hints.
Score per drawing = mean of yes 1, partly 0.5, no 0 over the row's facts. Output: runs/bench_judge/<candidate>/<row>/report.json
"""
import argparse
import hashlib
import json
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import criteria_v3_compare as C

ROOT = C.ROOT
OUT = ROOT / 'runs/bench_judge'
BENCH = ROOT / 'runs/bench_v1'
FACTS = json.loads((ROOT / 'runs/bench_facts/facts_all.json').read_text())
JUDGE = 'gpt-6-astra'
C.OUT = OUT
SYSTEM = (
    'Judge one image of a scientific figure against a fixed list of facts. Do not prefer pictures over boxes. '
    'A clear labeled box, arrow or caption that states the fact counts as showing it. Only what is visible in the image counts.\n'
    'For each numbered fact say shown: yes, partly, or no.\n'
    'Return only JSON: {"shown":["yes","no",...]} with exactly one entry per fact, in order.\n'
)
POINTS = {'yes': 1.0, 'partly': 0.5, 'no': 0.0}


def image_for(cand, row_id, frozen):
    if cand == 'original':
        return ROOT / 'browser' / frozen[row_id]['image']
    return BENCH / cand / row_id / 'redraw.png'


def one(cand, row_id, frozen):
    folder = OUT / cand / row_id
    report = folder / 'report.json'
    if report.exists():
        return 'skipped'
    src = image_for(cand, row_id, frozen)
    if not src.exists():
        return 'no_image'
    neutral = OUT / '_img' / (hashlib.sha256(src.read_bytes()).hexdigest()[:20] + src.suffix)
    if not neutral.exists():
        neutral.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(src, neutral)
    facts = FACTS[row_id]
    numbered = '\n'.join(f'{i + 1}. {f["fact"]}' for i, f in enumerate(facts))
    text, _ = C.call(folder, JUDGE, 'medium', 'FACTS:\n' + numbered + '\nReturn only the JSON.', SYSTEM, [neutral], timeout=600)
    shown = C.json_from(text).get('shown', [])
    if len(shown) != len(facts) or any(s not in POINTS for s in shown):
        raise RuntimeError('bad judge output')
    pts = [POINTS[s] for s in shown]
    extra = [p for p, f in zip(pts, facts) if not f['in_paper_text']]
    C.save(report, {'row': row_id, 'candidate': cand, 'shown': shown, 'n': len(facts), 'kept': sum(pts) / len(pts),
                    'kept_beyond_text': (sum(extra) / len(extra)) if extra else None, 'n_beyond_text': len(extra)})
    return 'ok'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--candidates', nargs='+', required=True)
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--workers', type=int, default=2)
    args = ap.parse_args()
    frozen = {f['id']: f for f in json.loads((ROOT / 'browser/frozen_selection.json').read_text())['figures']}
    rows = [r for r in FACTS]
    if args.limit:
        rows = rows[:args.limit]
    jobs = [(c, r) for r in rows for c in args.candidates]
    done = [0]

    def task(job):
        try:
            result = one(job[0], job[1], frozen)
        except Exception as error:
            result = 'error: ' + str(error)[:80]
        done[0] += 1
        print(f'{done[0]:4}/{len(jobs)} {job[0][:24]:25} {job[1][:34]:36} {result}', flush=True)

    with ThreadPoolExecutor(args.workers) as pool:
        list(pool.map(task, jobs))
    for c in args.candidates:
        vals = [json.loads(p.read_text())['kept'] for p in (OUT / c).glob('*/report.json')] if (OUT / c).exists() else []
        print(c, len(vals), 'mean kept', round(sum(vals) / len(vals), 3) if vals else None)


if __name__ == '__main__':
    main()
