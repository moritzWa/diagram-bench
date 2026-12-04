#!/usr/bin/env python3
"""Scoring fact lists for the benchmark: up to 15 facts per published figure, plus a flag for each fact saying whether
the paper text (the brief) already states it. Separate from the hint lists given to the drawing models.
Subscription only (ChatGPT). Resumable. usage: bench_facts.py [--workers 2] [--limit N]
Output: runs/bench_facts/<row>/facts.json  and  runs/bench_facts/facts_all.json
"""
import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import criteria_v3_compare as C

ROOT = C.ROOT
OUT = ROOT / 'runs/bench_facts'
HINTS = ROOT / 'runs/hints_v5'
MODEL = 'gpt-6-astra'
C.OUT = OUT
FACT_SYSTEM = (
    'You list what a published scientific figure shows. List up to 15 distinct facts, most important first: entities, steps, '
    'relations, groupings, locations, structures, and what the figure marks as proposed or uncertain. Each fact is one short '
    'plain sentence about the subject, never about the picture (no colors, positions or shapes). No facts from general knowledge. '
    'Return only JSON: {"facts":[{"fact":"..."}]}\n'
)
BRIEF_SYSTEM = (
    'The BRIEF is paper text. For each numbered fact, does the BRIEF state that fact, in words or numbers? yes or no. '
    'Do not infer from general knowledge. Return only JSON: {"in_brief":[true,false]} with one entry per fact, in order.\n'
)


def one(row):
    folder = OUT / row['id']
    done = folder / 'facts.json'
    if done.exists():
        return 'skipped'
    image = Path(row['image'])
    text, _ = C.call(folder / 'enumerate', MODEL, 'medium', 'Return only the JSON object.', FACT_SYSTEM, [image], timeout=600)
    facts = [x['fact'].strip() for x in C.json_from(text).get('facts', []) if x.get('fact')][:15]
    if not facts:
        raise RuntimeError('no facts')
    numbered = '\n'.join(f'{i + 1}. {f}' for i, f in enumerate(facts))
    brief = Path(row['brief']).read_text()
    text, _ = C.call(folder / 'in_brief', MODEL, 'low', 'BRIEF:\n' + brief[:30000] + '\nFACTS:\n' + numbered + '\nReturn only the JSON.',
                     BRIEF_SYSTEM, [], timeout=600)
    flags = C.json_from(text).get('in_brief', [])
    if len(flags) != len(facts):
        raise RuntimeError('flag count')
    C.save(done, {'figure_id': row['id'], 'model': MODEL,
                  'facts': [{'fact': f, 'in_paper_text': bool(b)} for f, b in zip(facts, flags)]})
    return 'ok'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--workers', type=int, default=2)
    ap.add_argument('--limit', type=int, default=0)
    args = ap.parse_args()
    rows = [r for r in json.loads((HINTS / 'rows.json').read_text()) if not r['no_paper_text']]
    if args.limit:
        rows = rows[:args.limit]
    results = {}

    def task(row):
        try:
            results[row['id']] = one(row)
        except Exception as error:
            results[row['id']] = 'error: ' + str(error)[:100]
        print(f'{len(results):3}/{len(rows)} {row["id"][:36]:38} {results[row["id"]]}', flush=True)

    with ThreadPoolExecutor(args.workers) as pool:
        list(pool.map(task, rows))
    allfacts = {}
    for r in rows:
        p = OUT / r['id'] / 'facts.json'
        if p.exists():
            allfacts[r['id']] = json.loads(p.read_text())['facts']
    C.save(OUT / 'facts_all.json', allfacts)
    bad = [k for k, v in results.items() if v.startswith('error')]
    print('done', len(allfacts), 'with facts;', len(bad), 'errors', flush=True)
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
