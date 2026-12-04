#!/usr/bin/env python3
"""Compact blinded visual calibration through Codex; never generates diagrams."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

from PIL import Image, ImageOps
import subscription_pilot as H

ROOT = H.ROOT
PILOT = ROOT / 'runs/subscription_10'
OUT = PILOT / 'visual_calibration'
AXES = ('representation', 'relationships', 'semantic_encoding', 'explanatory_economy')
SWAPS = ('pmc-PMC13752573-f1', 'arxiv-2609.03843-f3', 'arxiv-2611.05483-f1')
VERSION = 'visual-explanation-v1'


def validate(report, known_ids):
    if set(report) != {'version', 'images'} or report['version'] != VERSION or set(report['images']) != {'A', 'B'}:
        raise ValueError('unexpected report identity or image keys')
    for label, image in report['images'].items():
        if set(image) != set(AXES):
            raise ValueError('missing or extra dimension')
        for axis, entry in image.items():
            if set(entry) != {'score', 'evidence', 'gap', 'scope_ids', 'uncertain'}:
                raise ValueError('unexpected evidence fields')
            if type(entry['score']) is not int or not 0 <= entry['score'] <= 4:
                raise ValueError('score outside anchored scale')
            if not isinstance(entry['evidence'], str) or len(entry['evidence'].strip()) < 20:
                raise ValueError('missing localized evidence')
            if not isinstance(entry['gap'], str) or (entry['score'] < 4 and len(entry['gap'].strip()) < 8):
                raise ValueError('low score needs specific gap')
            if type(entry['uncertain']) is not bool:
                raise ValueError('uncertainty must be boolean')
            if not isinstance(entry['scope_ids'], list) or not entry['scope_ids'] or any(i not in known_ids for i in entry['scope_ids']):
                raise ValueError('unknown or absent scope item')
    return report


def visual_pass(profile):
    return all(profile[axis]['score'] >= 3 and not profile[axis]['uncertain'] for axis in AXES)


def scope(row):
    rubric = json.loads((ROOT / row['paths']['rubric']).read_text())
    return {'summary': rubric['summary'], 'items': [
        {k: item[k] for k in ('id', 'type', 'description', 'source', 'target', 'members')}
        for item in rubric['content_items']]}


def immutable_image(source, target, grayscale=False):
    with Image.open(source) as image:
        image = image.convert('RGB')
        if grayscale:
            image = ImageOps.grayscale(image).convert('RGB')
        import io
        stream = io.BytesIO()
        image.save(stream, format='PNG')
        content = stream.getvalue()
    if target.exists() and target.read_bytes() != content:
        raise ValueError('refusing changed control image: ' + str(target))
    if not target.exists():
        target.write_bytes(content)


def run_pair(row, variant):
    folder = OUT / row['row_id'] / variant
    folder.mkdir(parents=True, exist_ok=True)
    context = scope(row)
    ids = {i['id'] for i in context['items']}
    reference = PILOT / 'rows' / row['row_id'] / 'original.png'
    candidate = PILOT / 'candidates' / row['row_id'] / H.MODEL / 's1.png'
    if variant == 'grayscale':
        order = [('reference_color', reference, False), ('reference_grayscale', reference, True)]
        # Color image is not always first, even for the diagnostic control.
    else:
        order = [('reference', reference, False), ('candidate', candidate, False)]
    if int(hashlib.sha256(row['row_id'].encode()).hexdigest()[:8], 16) % 2:
        order.reverse()
    if variant == 'swap':
        order.reverse()
    images = []
    mapping = {}
    for label, (kind, source, gray) in zip(('A', 'B'), order):
        path = folder / f'image_{label.lower()}.png'
        immutable_image(source, path, gray)
        images.append(path)
        mapping[label] = kind
    # Mapping never enters the request. User sees neutral labels/file paths.
    H.save(folder / 'mapping.json', mapping)
    policy = (ROOT / 'prompts/judge_visual_explanation.md').read_text()
    system = policy.split('## Judge instructions\n\n', 1)[1].split('\n## Deterministic interpretation', 1)[0]
    system += '\n\nCONTENT SCOPE (not a layout specification):\n' + json.dumps(context, ensure_ascii=False)
    raw = H.call(folder, 'visual', 'Assess image A and image B independently. Return the required JSON.', images,
                 effort='low', system_prefix=system, neutral_image_paths=True)
    report = validate(H.json_reply(raw), ids)
    H.save(folder / 'report.json', report)
    return report


def summarize():
    rows = json.loads((PILOT / 'index.json').read_text())['rows']
    results, controls = [], []
    for row in rows:
        folder = OUT / row['row_id']
        path = folder / 'base/report.json'
        if not path.exists():
            continue
        base = json.loads(path.read_text())['images']
        mapping = json.loads((folder / 'base/mapping.json').read_text())
        profiles = {mapping[label]: profile for label, profile in base.items()}
        record = {'row_id': row['row_id'], 'profiles': profiles,
                  'visual_pass': {kind: visual_pass(profile) for kind, profile in profiles.items()}}
        swap_path = folder / 'swap/report.json'
        if swap_path.exists():
            swapped = json.loads(swap_path.read_text())['images']
            order = json.loads((folder / 'swap/mapping.json').read_text())
            alt = {order[label]: profile for label, profile in swapped.items()}
            deltas = {kind: {a: alt[kind][a]['score'] - profiles[kind][a]['score'] for a in AXES}
                      for kind in profiles}
            unstable = any(abs(d) > 1 for ds in deltas.values() for d in ds.values())
            unstable |= any(visual_pass(profiles[k]) != visual_pass(alt[k]) for k in profiles)
            unstable |= any(profiles[k][a]['uncertain'] != alt[k][a]['uncertain'] for k in profiles for a in AXES)
            controls.append({'row_id': row['row_id'], 'kind': 'order_swap', 'deltas': deltas, 'unstable': unstable})
            record['swap_profiles'] = alt
            record['order_sensitive'] = unstable
        gray_path = folder / 'grayscale/report.json'
        if gray_path.exists():
            gray = json.loads(gray_path.read_text())['images']
            order = json.loads((folder / 'grayscale/mapping.json').read_text())
            gray = {order[label]: profile for label, profile in gray.items()}
            ds = {a: gray['reference_grayscale'][a]['score'] - gray['reference_color'][a]['score'] for a in AXES}
            controls.append({'row_id': row['row_id'], 'kind': 'grayscale', 'deltas': ds,
                             'unstable': any(abs(ds[a]) > 1 for a in ('representation', 'relationships'))})
        results.append(record)
    receipts = [json.loads(p.read_text()) for p in OUT.glob('*/*/visual.receipt.json')]
    summary = {'version': VERSION, 'rows': results, 'controls': controls, 'calls': len(receipts),
               'cache_read_tokens': sum((r.get('usage') or {}).get('cache_read') or 0 for r in receipts),
               'uncached_input_tokens': sum((r.get('usage') or {}).get('input_tokens') or 0 for r in receipts),
               'output_tokens': sum((r.get('usage') or {}).get('output_tokens') or 0 for r in receipts),
               'paid_api_charge_usd': 0, 'candidate_prompt_changed': False, 'new_diagrams_generated': 0,
               'strict_pass_rule': 'all four dimensions >=3, no uncertainty; experimental, not human-validated',
               'candidate_visual_passes': sum(r['visual_pass']['candidate'] for r in results),
               'reference_visual_passes': sum(r['visual_pass']['reference'] for r in results),
               'unstable_controls': sum(c['unstable'] for c in controls)}
    H.save(OUT / 'summary.json', summary)
    lines = ['# Visual explanation calibration', '',
             'The candidate task and all twenty input images are unchanged. One Sol judge evaluates anonymous pairs. No overall quality number is invented.', '',
             '| Row | Reference R / Relations / Encoding / Economy | Redraw R / Relations / Encoding / Economy | Strict visual pass, reference / redraw |',
             '| --- | --- | --- | --- |']
    for r in results:
        a = ' / '.join(str(r['profiles']['reference'][d]['score']) for d in AXES)
        b = ' / '.join(str(r['profiles']['candidate'][d]['score']) for d in AXES)
        lines.append(f'| {r["row_id"]} | {a} | {b} | {r["visual_pass"]["reference"]} / {r["visual_pass"]["candidate"]} |')
    lines += ['', f'Completed pair assessments: {len(receipts)}. Unstable controls: {summary["unstable_controls"]}.',
              'Strict visual pass requires >=3 in every dimension and no uncertainty. This is a proposed hard threshold, not established human ground truth.',
              'A visual pass does not establish scientific correctness. The four existing reference/brief calibration flags remain separate.',
              'No hidden source-role labels or legacy scores were sent to the judge. Publication style may still reveal provenance.',
              'Order controls and grayscale controls use the same model, not independent raters. Do not equate consistency with correctness.']
    (OUT / 'REPORT.md').write_text('\n'.join(lines) + '\n')
    print(json.dumps({k: v for k, v in summary.items() if k not in ('rows', 'controls')}), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['run', 'report'])
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    # Reuse subscription transport and guards, but keep calibration accounting
    # separate from the original pilot receipts/summary.
    H.OUT = OUT
    if args.command == 'run':
        H.quota()
        rows = json.loads((PILOT / 'index.json').read_text())['rows']
        for row in rows:
            run_pair(row, 'base')
            summarize()
        for row in rows:
            if row['row_id'] in SWAPS:
                run_pair(row, 'swap')
        run_pair(rows[0], 'grayscale')
        H.quota()
    summarize()


if __name__ == '__main__':
    main()
