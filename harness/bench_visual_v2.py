#!/usr/bin/env python3
"""Defect-first visual assessment of the fixed inspection sample. Preserves v1.
Run --check first for the user-flagged Luna example, or no flags for the 50-row sample.
Ratings remain model judgments, not validated human ground truth. No content/visual composite.
"""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import bench_visual as V
import criteria_v3_compare as C

ROOT = C.ROOT
OUT = ROOT / 'runs/bench_visual_v2_detail'
SYSTEM = '''Inspect one scientific/technical diagram for visible communication defects.
Subject facts supply context; do not count factual coverage here. Judge the actual pixels.
First inspect ALL regions, including lower sections, fine labels and long connectors.
Record concrete defects before assigning ratings. For each defect give kind, visible location,
and what becomes harder to read or trace. Use major only when a specific label/relationship
is obscured, ambiguous or disconnected; minor for a local defect that remains easy to interpret.
Check these explicitly:
- text on top of text, borders or connectors; labels crowded against arrowheads;
- explanatory text spilling outside its intended enclosing group, even if still inside a larger background group or the canvas;
- arrowheads stopping short of targets, landing inside unrelated elements, ambiguous junctions,
  or connectors passing through text or unrelated nodes;
- grouping/hierarchy that contradicts the reading path, cramped or hard-to-trace routing;
- whether the representation actually explains the subject instead of merely naming it.
An arrow ending clearly on a target border is correct. Whitespace alone is not a gap.
Containment can be intentional; do not call all nested shapes collisions. Typography may cross
an open header intentionally only if it remains clearly readable and does not break a relationship.
Do not assume a published image is better. Boxes/arrows can be ideal for abstract structures.
Do not require extra colors, anatomy, icons, reference-style imitation or decoration.

Rate four dimensions no/partly/yes:
legibility: labels and annotations readable, clear of collisions, clipping and unintended spill;
organization: grouping and hierarchy support the reading path and appropriate use of space;
relationships: endpoints, direction, containment and connector routing are clear;
visual_explanation: the visual structures make the central subject relationships understandable.
Yes: no specific visible defect in that dimension. Partly: useful but at least one specific visible
defect or explanatory gap, including a local defect. No: central communication in that dimension fails extensively.
If you identify a major defect in a dimension, that dimension cannot be yes.
Do not excuse a major defect merely because most other labels/relationships are good.
Each partly/no rating must name its concrete gap. Evidence must cite a visible location.
If the image is too small to inspect a detail, set uncertain true rather than inventing a defect.
Use no/partly/yes as judgments, not a claim of human-validated accuracy.

Return strict JSON with ordinary quoted strings and no markdown:
{"defects":[{"dimension":"legibility","kind":"text_overlap","location":"...","evidence":"...","severity":"major"}],
"criteria":{
"legibility":{"rating":"partly","evidence":"...","gap":"...","uncertain":false},
"organization":{"rating":"yes","evidence":"...","gap":"","uncertain":false},
"relationships":{"rating":"partly","evidence":"...","gap":"...","uncertain":false},
"visual_explanation":{"rating":"yes","evidence":"...","gap":"","uncertain":false}}}
Use an empty defects array when no specific defects are found.'''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()
    V.OUT = OUT
    C.OUT = OUT
    V.SYSTEM = SYSTEM
    # Inspect the whole diagram and readable overlapping crops of that SAME image.
    # No reference image or model identity is sent to the judge.
    original_call = C.call
    def detailed_call(folder, model, effort, prompt, system, images, timeout=600):
        from PIL import Image
        import hashlib
        full = images[0]
        extra = []
        with Image.open(full) as image:
            w, h = image.size
            for index, box in enumerate([(0, 0, int(w*.6), int(h*.6)), (int(w*.4), 0, w, int(h*.6)), (0, int(h*.4), int(w*.6), h), (int(w*.4), int(h*.4), w, h)]):
                path = OUT / '_img' / (hashlib.sha256(Path(full).read_bytes()).hexdigest() + '_detail' + str(index) + '.png')
                if not path.exists():
                    image.crop(box).save(path)
                extra.append(path)
        return original_call(folder, model, effort, prompt + '\nThe first image is the whole diagram. The remaining four images are overlapping detail crops of that same diagram; use the full image to judge context.', system, images + extra, timeout=timeout)
    C.call = detailed_call
    facts = json.loads((ROOT / 'runs/bench_facts/facts_all.json').read_text())
    frozen = {f['id']: f for f in json.loads((ROOT / 'browser/frozen_selection.json').read_text())['figures']}
    models = ['original', 'openai__gpt-6.1-sol', 'openai__gpt-6.2-astra', 'openai__gpt-6.2-sol', 'openai__gpt-6-luna',
              'anthropic__claude-fable-5-2', 'anthropic__claude-opus-5-5', 'anthropic__claude-sonnet-5-5', 'anthropic__claude-haiku-5-5']
    ids = json.loads((ROOT / 'viewer/inspection50.sample.json').read_text())['ids']
    jobs = [('openai__gpt-6-luna', 'arxiv-2607.09805-f2')] if args.check else [(m, fid) for fid in ids for m in models]
    failures = []
    def task(job):
        model, fid = job
        receipt_path = ROOT / 'runs/bench_v1' / model / fid / 'receipt.json'
        if model != 'original' and receipt_path.exists() and 'provider.content-filter' in json.loads(receipt_path.read_text()).get('error', ''):
            print('REFUSED', *job, flush=True)
            return
        try:
            V.one(model, fid, frozen, facts)
            report = json.loads((OUT / model / fid / 'report.json').read_text())
            if not isinstance(report.get('defects'), list):
                raise ValueError('missing defect inspection')
            for defect in report['defects']:
                if defect.get('severity') == 'major' and report['criteria'][defect['dimension']]['rating'] == 'yes':
                    raise ValueError('major defect contradicts yes')
            print('OK', *job, flush=True)
        except Exception as error:
            failures.append({'model': model, 'id': fid, 'error': str(error)[:200]})
            print('ERROR', *job, str(error)[:150], flush=True)
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(task, jobs))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / ('check_failures.json' if args.check else 'failures.json')).write_text(json.dumps(failures, indent=2))
    if args.check:
        if failures:
            raise SystemExit(1)
        p = OUT / jobs[0][0] / jobs[0][1] / 'report.json'
        print(p.read_text(), flush=True)


if __name__ == '__main__':
    main()
