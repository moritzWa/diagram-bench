"""Strict visual-richness quality policy, independent of drawing generation.

The levels are explicit benchmark design choices, not empirically fitted weights.
Correct text/boxes cannot earn a high overall score under this policy.
"""
import copy
import math
import hashlib
from pathlib import Path

VERSION = 'visual-richness-v1'
COVERAGE_FACTORS = {0: .10, 1: .20, 2: .40, 3: .70, 4: 1.0}
RETENTION_FACTORS = {0: .10, 1: .25, 2: .50, 3: .80, 4: 1.0}
COVERAGE_NAMES = {0: 'text-and-box summary', 1: 'token illustration', 2: 'partial visual explanation',
                  3: 'substantial visual explanation', 4: 'rich visual explanation'}


def verify_images(report, candidate_path, root):
    for path, key in [(Path(candidate_path), 'image_sha256'),
                      (Path(root) / report.get('reference_image', ''), 'reference_image_sha256')]:
        if not path.is_file() or report.get(key) != hashlib.sha256(path.read_bytes()).hexdigest():
            raise ValueError('visual-richness report does not match its candidate/reference images')


def validate(report):
    if report.get('version') != VERSION:
        raise ValueError('wrong visual-richness version')
    for key in ('coverage_level', 'reference_retention_level'):
        if type(report.get(key)) is not int or not 0 <= report[key] <= 4:
            raise ValueError(key + ' must be an integer 0..4')
    for key in ('visible_evidence', 'missing_visual_explanation'):
        if not isinstance(report.get(key), list) or any(not isinstance(x, str) or not x.strip() for x in report[key]):
            raise ValueError(key + ' must contain evidence strings')
    if not report['visible_evidence']:
        raise ValueError('localized visible evidence required')
    if min(report['coverage_level'], report['reference_retention_level']) < 4 and not report['missing_visual_explanation']:
        raise ValueError('sub-maximal levels require missing-explanation evidence')
    if type(report.get('uncertain')) is not bool:
        raise ValueError('uncertain must be boolean')
    return report


def apply(fidelity_result, report):
    """Actual final-score computation. Missing/uncertain evidence fails closed.

    quality = fidelity * min(absolute richness factor, reference-retention factor)
    min avoids charging twice for the same lost visual explanation. No averaging
    allows correct labels to compensate for a text-only drawing.
    """
    out = copy.deepcopy(fidelity_result)
    fidelity = out.get('fidelity_score', out.get('graded_score'))
    fidelity_pass = out.get('fidelity_pass', out.get('flawless_pass'))
    if fidelity is not None and (not isinstance(fidelity, (int, float)) or isinstance(fidelity, bool)
                                 or not math.isfinite(fidelity) or not 0 <= fidelity <= 100):
        raise ValueError('fidelity score must be finite and within 0..100')
    out.update(fidelity_score=fidelity, fidelity_pass=fidelity_pass, score_policy=VERSION,
               graded_score=None, flawless_pass=None, flawless_pass_any=None,
               visual_richness_pass=None, visual_richness_factor=None)
    if out.get('status') in ('refused', 'format_failure') or out.get('integrity_violation'):
        out['graded_score'] = None if out.get('status') == 'refused' else 0.0
        out['flawless_pass'] = None if out.get('status') == 'refused' else False
        return out
    if report is None:
        out['status'] = 'needs_visual_richness'
        return out
    validate(report)
    out['visual_richness'] = copy.deepcopy(report)
    if report['uncertain'] or fidelity is None:
        out['status'] = 'visual_richness_uncertain'
        return out
    coverage = report['coverage_level']
    retention = report['reference_retention_level']
    factor = min(COVERAGE_FACTORS[coverage], RETENTION_FACTORS[retention])
    visual_pass = coverage >= 3 and retention >= 3
    out.update(status='scored_visual_richness', graded_score=round(fidelity * factor, 2),
               visual_richness_factor=factor, visual_richness_pass=visual_pass,
               visual_richness_category=COVERAGE_NAMES[coverage],
               flawless_pass=bool(fidelity_pass and visual_pass),
               flawless_pass_any=bool(fidelity_pass and visual_pass))
    return out
