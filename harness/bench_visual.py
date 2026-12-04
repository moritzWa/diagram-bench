#!/usr/bin/env python3
"""Experimental visual-quality pilot. Separate from content credit; no combined score.
Uses the existing subscription-only call wrapper and anonymous image paths.
"""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import bench_judge as B
import criteria_v3_compare as C

OUT = C.ROOT / 'runs/bench_visual_v1'
C.OUT = OUT
KEYS = ('legibility', 'organization', 'relationships', 'visual_explanation')
SYSTEM = '''Evaluate the visual communication of this scientific/technical diagram.
The numbered facts define its subject, not a checklist to count here. Content retention is scored separately.
Judge only observable evidence. Do not guess tiny unreadable details. Do not assume the image is published or generated.
Use these four criteria:
legibility: labels are readable at the supplied resolution, with sufficient contrast and no material collisions or clipping.
organization: grouping, hierarchy and reading order make the central structure easy to follow, without unnecessary crowding or disconnected prose.
relationships: connections, direction, containment, comparisons and shared identities are visually unambiguous where relevant to this subject.
visual_explanation: the appropriate visual structures carry the central explanation instead of merely listing its terms. For abstract workflows, architecture and dependencies, boxes and arrows may be ideal and can fully satisfy this. For physical/spatial subjects, assess what geometry, context or transformations actually explain. Never require decorative anatomy, icons, extra colors or copying a reference layout. Monochrome may fully satisfy every criterion.
For each criterion choose no, partly or yes. Yes means the central communication succeeds with at most local minor defects; partly means useful communication but a material gap; no means little useful communication or a central failure.
Give a localized visible observation and, unless yes, the specific communication gap. If uncertain, set uncertain true; do not silently treat uncertainty as success.
Return JSON only: {"criteria":{"legibility":{"rating":"yes","evidence":"...","gap":"","uncertain":false},"organization":{...},"relationships":{...},"visual_explanation":{...}}}.
These are experimental judgments, not independently validated human quality scores.'''


def one(candidate, fid, frozen, facts):
    folder = OUT / candidate / fid
    if (folder / 'report.json').exists():
        return
    image = B.image_for(candidate, fid, frozen)
    if not image.exists():
        raise RuntimeError('missing image')
    import hashlib, shutil
    neutral = OUT / '_img' / (hashlib.sha256(image.read_bytes()).hexdigest() + image.suffix)
    neutral.parent.mkdir(parents=True, exist_ok=True)
    if not neutral.exists():
        shutil.copy(image, neutral)
    prompt = 'SUBJECT FACTS:\n' + '\n'.join(f'{i+1}. {f["fact"]}' for i, f in enumerate(facts[fid]))
    text, _ = C.call(folder, 'gpt-6-astra', 'medium', prompt, SYSTEM, [neutral], timeout=600)
    data = C.json_from(text)
    criteria = data['criteria']
    for key in KEYS:
        entry = criteria[key]
        if entry['rating'] not in ('no', 'partly', 'yes') or not entry.get('evidence') or not isinstance(entry.get('uncertain'), bool):
            raise ValueError('invalid criterion ' + key)
        if entry['rating'] != 'yes' and not entry.get('gap'):
            raise ValueError('missing gap ' + key)
    C.save(folder / 'report.json', data)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--limit', type=int, default=10)
    args = ap.parse_args()
    frozen = {f['id']: f for f in json.loads((C.ROOT / 'browser/frozen_selection.json').read_text())['figures']}
    facts = json.loads((C.ROOT / 'runs/bench_facts/facts_all.json').read_text())
    candidates = ['original', 'openai__gpt-6.1-sol', 'openai__gpt-6.2-astra', 'openai__gpt-6.2-sol', 'openai__gpt-6-luna']
    jobs = [(c, fid) for fid in list(facts)[:args.limit] for c in candidates]
    def task(job):
        try:
            one(*job, frozen, facts)
            print('OK', *job, flush=True)
        except Exception as e:
            print('ERROR', *job, str(e)[:160], flush=True)
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(task, jobs))
    summary = {}
    for c in candidates:
        reports = [json.loads(p.read_text()) for p in (OUT / c).glob('*/report.json')]
        summary[c] = {'n': len(reports), 'criteria': {k: {v: sum(r['criteria'][k]['rating'] == v for r in reports) for v in ('no', 'partly', 'yes')} for k in KEYS}, 'uncertain_entries': sum(r['criteria'][k]['uncertain'] for r in reports for k in KEYS)}
    C.save(OUT / 'summary.json', summary)
    print(json.dumps(summary), flush=True)


if __name__ == '__main__':
    main()
