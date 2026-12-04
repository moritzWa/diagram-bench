#!/usr/bin/env python3
"""Evaluator calibration using two human-preference anchors and eight held-outs."""
import argparse
import json
from pathlib import Path
from PIL import Image
import calibrate_visual as V
import subscription_pilot as H

ROOT, PILOT = V.ROOT, V.PILOT
OUT = PILOT / 'visual_calibration_v2'
ANCHORS = ('pmc-PMC13752573-f1', 'arxiv-2609.03843-f3')
VERSION = 'visual-explanation-v2'


def validate(report, known):
    if report.get('version') != VERSION:
        raise ValueError('wrong calibration version')
    import copy
    normalized = copy.deepcopy(report)
    normalized['version'] = V.VERSION
    for profile in normalized['images'].values():
        for entry in profile.values():
            central = entry.pop('central_gap', None)
            if type(central) is not bool:
                raise ValueError('central_gap must be boolean')
            if central and entry['score'] >= 3:
                raise ValueError('central explanatory gap cannot earn >=3')
    V.validate(normalized, known)
    return report


def assess(row, variant):
    folder = OUT / row['row_id'] / variant
    folder.mkdir(parents=True, exist_ok=True)
    images = []
    for i, fid in enumerate(ANCHORS, 1):
        for side, source in [('a', PILOT / 'rows' / fid / 'original.png'),
                             ('b', PILOT / 'candidates' / fid / H.MODEL / 's1.png')]:
            path = folder / f'anchor_{i}_{side}.png'
            V.immutable_image(source, path)
            images.append(path)
    mapping = json.loads((PILOT / 'visual_calibration' / row['row_id'] / 'base/mapping.json').read_text())
    if variant == 'swap':
        mapping = {'A': mapping['B'], 'B': mapping['A']}
    for label, kind in mapping.items():
        source = (PILOT / 'rows' / row['row_id'] / 'original.png' if kind == 'reference'
                  else PILOT / 'candidates' / row['row_id'] / H.MODEL / 's1.png')
        path = folder / f'target_{label.lower()}.png'
        V.immutable_image(source, path)
        images.append(path)
    H.save(folder / 'mapping.json', mapping)
    scope = V.scope(row)
    first = (ROOT / 'prompts/judge_visual_explanation.md').read_text().split('## Judge instructions\n\n', 1)[1].split('\n## Deterministic interpretation', 1)[0]
    rules = (ROOT / 'prompts/judge_visual_explanation_v2.md').read_text()
    system = first + '\n\nAUTHORITATIVE CALIBRATION CLARIFICATIONS:\n' + rules
    system += '\n\nTARGET CONTENT SCOPE:\n' + json.dumps(scope, ensure_ascii=False)
    raw = H.call(folder, 'visual', 'The final two images are targets A and B. Assess only those. Return v2 JSON.',
                 images, effort='low', system_prefix=system, neutral_image_paths=True)
    report = validate(H.json_reply(raw), {i['id'] for i in scope['items']})
    H.save(folder / 'report.json', report)


def summarize():
    rows = json.loads((PILOT / 'index.json').read_text())['rows']
    results, controls = [], []
    for row in rows:
        folder = OUT / row['row_id']
        if not (folder / 'base/report.json').exists():
            continue
        base = json.loads((folder / 'base/report.json').read_text())['images']
        mapping = json.loads((folder / 'base/mapping.json').read_text())
        profiles = {mapping[k]: v for k, v in base.items()}
        record = {'row_id': row['row_id'], 'profiles': profiles,
                  'visual_pass': {k: V.visual_pass(p) for k, p in profiles.items()}}
        if (folder / 'swap/report.json').exists():
            alt = json.loads((folder / 'swap/report.json').read_text())['images']
            order = json.loads((folder / 'swap/mapping.json').read_text())
            alt = {order[k]: v for k, v in alt.items()}
            ds = {k: {a: alt[k][a]['score'] - profiles[k][a]['score'] for a in V.AXES} for k in profiles}
            unstable = any(abs(d) > 1 for p in ds.values() for d in p.values())
            unstable |= any(V.visual_pass(alt[k]) != V.visual_pass(profiles[k]) for k in profiles)
            unstable |= any(alt[k][a]['central_gap'] != profiles[k][a]['central_gap'] for k in profiles for a in V.AXES)
            record.update(swap_profiles=alt, order_sensitive=unstable)
            controls.append({'row_id': row['row_id'], 'unstable': unstable, 'deltas': ds})
        results.append(record)
    receipts = [json.loads(p.read_text()) for p in OUT.glob('*/*/visual.receipt.json')]
    summary = {'version': VERSION, 'human_anchor_ids': list(ANCHORS), 'rows': results, 'controls': controls,
               'calls': len(receipts), 'paid_api_charge_usd': 0, 'new_diagrams_generated': 0,
               'uncached_input_tokens': sum((r.get('usage') or {}).get('input_tokens') or 0 for r in receipts),
               'cache_read_tokens': sum((r.get('usage') or {}).get('cache_read') or 0 for r in receipts),
               'output_tokens': sum((r.get('usage') or {}).get('output_tokens') or 0 for r in receipts),
               'candidate_visual_passes': sum(r['visual_pass']['candidate'] for r in results),
               'reference_visual_passes': sum(r['visual_pass']['reference'] for r in results),
               'unstable_controls': sum(c['unstable'] for c in controls),
               'note': 'Two human preference anchors are training data, not scored predictions. Eight held-out pairs; still one self-family judge, not human-validated.'}
    H.save(OUT / 'summary.json', summary)
    lines = ['# Human-anchored visual calibration v2', '', summary['note'], '',
             'Candidate prompts and drawings are unchanged. V1 results are retained separately, including its failure to distinguish the human BAFF example.', '',
             '| Row | Reference profile | Redraw profile | Strict visual pass: reference / redraw |', '| --- | --- | --- | --- |']
    for r in results:
        a = '/'.join(str(r['profiles']['reference'][d]['score']) for d in V.AXES)
        b = '/'.join(str(r['profiles']['candidate'][d]['score']) for d in V.AXES)
        lines.append(f'| {r["row_id"]} | {a} | {b} | {r["visual_pass"]["reference"]} / {r["visual_pass"]["candidate"]} |')
    lines += ['', 'Profile order: representation, relationships, semantic encoding, explanatory economy.',
              f'Order-sensitive controls: {summary["unstable_controls"]}. Scores remain provisional. No global score or post-hoc numeric cap.',
              'Source/fidelity flags remain separate. Reversed order is not an independent judge.']
    (OUT / 'REPORT.md').write_text('\n'.join(lines) + '\n')
    print(json.dumps({k: v for k, v in summary.items() if k not in ('rows', 'controls')}), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['run', 'report'])
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    H.OUT = OUT
    if args.command == 'run':
        H.quota()
        rows = json.loads((PILOT / 'index.json').read_text())['rows']
        for row in rows:
            if row['row_id'] not in ANCHORS:
                assess(row, 'base')
                summarize()
        # Two varied held-outs: one abstract circuit, one biological mechanism.
        for fid in ('arxiv-2611.05483-f1', 'pmc-PMC13752564-f3'):
            assess(next(row for row in rows if row['row_id'] == fid), 'swap')
        H.quota()
    summarize()
