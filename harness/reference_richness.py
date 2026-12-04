#!/usr/bin/env python3
"""Reference-relative richness check. Does not rescore the benchmark.

Moritz's stated criterion (Nov 19): labeled boxes and arrows are fine, but the redraw should usually
carry as many kinds of shapes, colors and drawn objects as the published figure. The judge enumerates
what each image contains, then compares counts. Rich-reference positive controls (same image twice)
must come out 'similar'. Reuses the subscription runner in binary_visual_checks.py.

usage: BINARY_MODEL=openai/gpt-6-astra BINARY_EFFORT=medium python3 harness/reference_richness.py run
"""
import json
import sys
import binary_visual_checks as B

B.OUT = B.RUN / 'reference_richness_v1'
B.VERSION = 'reference-richness-v1'
B.MAX_CALLS = 20
STABILITY_ROWS = ('arxiv-2611.04437-f2', 'pmc-PMC13752573-f1', 'pmc-PMC13744791-f3', 'pmc-PMC13752131-f1')
B.CHECKS = ('shapes', 'colors', 'objects')
LEVELS = ('fewer', 'similar', 'more')


def system_prompt():
    return (
        'You compare two diagrams of the same content: a published reference and a redraw.\n'
        'Labeled boxes, labeled arrows and text are normal and good. Do not penalize them. '
        'Do not judge scientific correctness, polish or layout.\n'
        'For each image list: shape_kinds (distinct kinds of drawn shapes other than plain rectangles and text, '
        'for example cell outline, receptor, helix, bracket, curved arrow, cluster of circles, cutaway), '
        'color_count (number of clearly different colors used for fills or lines, ignoring white, black and gray), '
        'drawn_objects (up to 6 things that depict an object rather than being text in a box).\n'
        'Then compare the redraw with the reference for shapes, colors and objects. Say fewer only if the redraw '
        'has clearly less, at least about a third less. Say more only if clearly more. Otherwise say similar.\n'
        'Return only this JSON:\n'
        '{"version":"reference-richness-v1","reference":{"shape_kinds":["..."],"color_count":0,"drawn_objects":["..."]},'
        '"candidate":{"shape_kinds":["..."],"color_count":0,"drawn_objects":["..."]},'
        '"shapes":"similar","colors":"similar","objects":"similar","evidence":"one sentence","low_confidence":false}\n'
    )


def prompt_for(row, variant):
    folder = B.RUN / 'visual_calibration' / row['row_id'] / 'base'
    mapping = json.loads((folder / 'mapping.json').read_text())
    roles = {kind: label for label, kind in mapping.items()}
    if variant == 'positive':
        roles = {'reference': 'A', 'candidate': 'B'}
    if variant == 'swap':
        roles = {kind: 'B' if label == 'A' else 'A' for kind, label in roles.items()}
    return (f'Reference: image {roles["reference"]}. Redraw: image {roles["candidate"]}. '
            'Return only the JSON object.')


def validate(report):
    if report.get('version') != B.VERSION:
        raise ValueError('wrong version')
    for side in ('reference', 'candidate'):
        part = report.get(side) or {}
        if not isinstance(part.get('shape_kinds'), list) or not isinstance(part.get('drawn_objects'), list):
            raise ValueError(side + ' lists required')
        if type(part.get('color_count')) is not int:
            raise ValueError(side + ' color_count must be an integer')
    for key in B.CHECKS:
        if report.get(key) not in LEVELS:
            raise ValueError(key + ' must be fewer, similar or more')
    if not isinstance(report.get('evidence'), str) or type(report.get('low_confidence')) is not bool:
        raise ValueError('evidence and low_confidence required')
    return report


def jobs(rows):
    for row in rows:
        yield row, 'base'
    for row in rows:
        if row['row_id'] in B.POSITIVES:
            yield row, 'positive'
    for row in rows:
        if row['row_id'] in STABILITY_ROWS:
            yield row, 'swap'
            yield row, 'repeat'


def summary(rows):
    lines = [f'{"row":22} {"shapes":8} {"colors":8} {"objects":8}  ref/cand: shape kinds, colors, objects']
    fewer = 0
    for row in rows:
        r = B.load_report(row['row_id'], 'base')
        if not r:
            continue
        fewer += any(r[k] == 'fewer' for k in B.CHECKS)
        ref, cand = r['reference'], r['candidate']
        lines.append(f'{row["row_id"]:22} {r["shapes"]:8} {r["colors"]:8} {r["objects"]:8}  '
                     f'{len(ref["shape_kinds"])}/{len(cand["shape_kinds"])}, {ref["color_count"]}/{cand["color_count"]}, '
                     f'{len(ref["drawn_objects"])}/{len(cand["drawn_objects"])}')
    for rid in B.POSITIVES:
        r = B.load_report(rid, 'positive')
        if r:
            lines.append(f'positive {rid}: shapes={r["shapes"]} colors={r["colors"]} objects={r["objects"]}')
    for rid in STABILITY_ROWS:
        base = B.load_report(rid, 'base')
        for variant in ('swap', 'repeat'):
            r = B.load_report(rid, variant)
            if r and base:
                same = all(r[k] == base[k] for k in B.CHECKS)
                lines.append(f'{variant} {rid}: shapes={r["shapes"]} colors={r["colors"]} objects={r["objects"]} same_as_base={same}')
    lines.append(f'rows with any "fewer": {fewer}/10')
    return '\n'.join(lines)


def main():
    B.system_prompt, B.prompt_for, B.validate, B.jobs = system_prompt, prompt_for, validate, jobs
    rows = json.loads((B.RUN / 'index.json').read_text())['rows']
    B.OUT.mkdir(parents=True, exist_ok=True)
    if len(list(jobs(rows))) != B.MAX_CALLS:
        raise SystemExit('call plan drifted')
    if sys.argv[1:] == ['run']:
        for row, variant in jobs(rows):
            B.assess(row, variant)
    text = summary(rows)
    (B.OUT / 'summary.txt').write_text(text + '\n')
    print(text)


if __name__ == '__main__':
    main()
