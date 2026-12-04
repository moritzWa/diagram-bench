#!/usr/bin/env python3
"""Publish a source/pixel audit of saved outputs. No network or model calls.

Findings are explicit current-assistant adjudications, not new blind judgments.
Raw model reports, briefs, rubrics, generation prompts and images are immutable.
"""
import hashlib
import json
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PILOT = ROOT / 'runs/subscription_10'
OUT = PILOT / 'independent_audit'
ANCHORS = {'pmc-PMC13752573-f1', 'arxiv-2609.03843-f3'}


def finding(fid, label, status, reference_status, reason, evidence, requirements, corrections, user_judgment='None needed to identify the listed concrete defects.'):
    return dict(row_id=fid, label=label, group='human_anchor' if fid in ANCHORS else 'held_out',
                redraw_verdict=status, reference_status=reference_status, reason=reason,
                image_evidence=evidence, mechanism_requirements=requirements,
                evaluator_corrections=corrections, later_user_judgment=user_judgment)


FINDINGS = [
    finding('pmc-PMC13752573-f1', 'BAFF', 'fail', 'suitable_with_hypothesis_limits',
            'Useful ligand symbols and pathways do not compensate for largely named receptor engagement/shedding and prose-heavy outcomes.',
            ['Reference depicts the bilayer, membrane receptors, scissors for cleavage and spatial downstream convergence.',
             'Redraw places receptor names in colored cards; cleavage is an elbow connector plus text, not a represented change of receptor form.',
             'The ADAM10 connector and dashed consequences connector visibly intersect labels.'],
            ['Distinguish soluble, oligomeric and membrane-bound ligand forms, receptor-associated signaling and soluble decoy formation.',
             'Keep the 60-mer canonical route and context-dependent outcomes explicitly proposed; do not present these as universal clinical facts.',
             'Do not require a particular membrane shape, exact molecular artwork, palette, or unprovided binding geometry.'],
            ['The legacy 66.64 is content credit times flaw penalties, not an overall explanatory-quality score.',
             'V1 giving both images 3/4 on all axes failed this human preference anchor; do not count V2 use of it as a correct prediction.']),
    finding('pmc-PMC13752564-f3', 'ER-phagy', 'fail', 'suitable_with_context_limits',
            'The redraw describes sequestration and fusion but does not depict the physical capture/degradation mechanism.',
            ['Its bottom row says ER sequestration in a double-membrane autophagosome, but draws generic text boxes, not enclosure of cargo.',
             'The reference shows membrane-associated receptors, enclosed cargo, autophagosome and lysosome stages.',
             'Both orderings retain representation=1 and economy=2; encoding changes from 3 to 2.'],
            ['Show receptor-associated ER cargo sequestration, degradation and the opposite interferon/replication effects in the appropriate infection contexts.',
             'Do not require precise molecular shapes or imply that every virus has the same effect.'],
            ['Encoding is borderline (2..3), but the strict visual-fail outcome is stable in both saved V2 orders.',
             'The overview previously used one broad order-sensitive label; distinguish axis sensitivity from an actual verdict flip.']),
    finding('pmc-PMC13744791-f3', 'H3K18 lactylation', 'fail', 'repair_needed',
            'The redraw mostly names recruitment and enzyme activity; the one nucleosome sketch does not graphically explain local recruitment/deposition.',
            ['Reference shows substrate transport, nuclear/chromatin context and proposed recruitment determinants.',
             'Reference selected-locus arrow runs directly into outcomes, while the reader-to-transcription chain is separately drawn; its connection is under-specified.',
             'Reference has a visible non-coding RAN typo; its explanatory prose correctly says RNA.'],
            ['Convey metabolic permission plus locus-selective recruitment converging on deposition, then downstream readers/effectors and context-dependent outcomes.',
             'Represent putative interactions as uncertain. Do not demand exact enzyme contacts, RNA tethering or universal reader specificity as established facts.'],
            ['A disconnected or summarized route is not proof of a new independent causal bypass. Retain a connectivity criticism, withdraw the confident invented-structure inference.',
             'Pretty biomolecular silhouettes do not repair a missing link; the reference is not a flawless gold standard.']),
    finding('pmc-PMC13690664-f7', 'Wheat lodging / PLS-SEM', 'uncertain', 'brief_incomplete',
            'A fair complete-fidelity verdict is unavailable: the paper supports paths that the brief withheld, while several numerical annotations occur only in the reference.',
            ['The redraw meaningfully encodes stem/root branches and soil-depth ordering; boxes are appropriate latent-variable notation here.',
             'The reference water-to-lignin-enzyme coefficient 0.457 is supported in the paper results paragraph omitted from the brief.',
             'R-squared values and some measurement loadings are visible in the reference but absent from normalized source paragraphs.'],
            ['Treat this as a fitted statistical path model, not proof that every arrow is an established biological causal mechanism.',
             'Require only signs, paths and coefficients actually supplied to the candidate; distinguish biological paths from measurement loadings.',
             'Prepare an audited future text scope or exempt figure-only measurements. Preserve the brief used for these drawings.'],
            ['The reference water-to-enzyme arrow is not fabricated: full-source support exists.',
             'Do not penalize missing unsupplied effects or demand exact reference-only R-squared values. Do not call the whole reference scientifically false.'],
            'Only the preferred presentation density of a legitimate statistical diagram is a taste call; missing source text is a pipeline issue, not a user-labeling task.'),
    finding('pmc-PMC13752131-f1', 'Brain/adipose toxicokinetics', 'pass', 'suitable_for_core_comparison_equation_caveat',
            'The core compartment comparison is genuinely graphical: perfusion versus separate brain blood/tissue exchange, with arterial/venous flow and clearance routes.',
            ['The redraw contrasts a single brain node with nested brain capillary blood and tissue, and shows gut-to-liver flow and separate adipose.',
             'Equations and the passive-BBB limitation are explicit; this is a mathematical compartment model, not a demand for anatomical artwork.',
             'The paper Eq. 4 literally uses max(ratio,1), while its prose says the modifier cannot exceed 1. This is an internal source conflict.'],
            ['Convey perfusion-limited adipose and the two brain alternatives; distinguish blood flow from passive BBB exchange and clearance.',
             'Quarantine the inconsistent Eq. 4 max/min expression. Do not require a candidate to reproduce the apparent typo.',
             'The lung shown in the reference is not specified in the supplied running text; do not invent a lung-omission failure for the redraw.'],
            ['Core graphical/scientific scope passes provisionally; do not silently certify every equation in the paper.',
             'Flow topology and compartment boundaries can explain a mechanism with boxes; count their informational role, not their shape category.'],
            'Optional later judgment: whether the compact mathematical view is sufficiently immediate. No need to adjudicate the paper Eq. 4 typo visually.'),
    finding('arxiv-2611.05483-f1', 'Conditional IQP', 'pass', 'suitable',
            'Classical estimation/optimization and the shared trained H-D-H deployment operation are explicitly connected; mathematical operators are appropriate visual primitives.',
            ['Redraw connects reference samples and phase information to classical estimators, MMD loss and parameter feedback.',
             'Its deployment unitary visibly contains H, D(theta*) and H before computational-basis measurement.',
             'The reference already has phase evaluation to MMD and MMD-to-parameter-update connections within a labeled classical estimator.'],
            ['Distinguish classical training from quantum deployment, condition-dependent encodings from one shared trained unitary, and training estimates from sampled outputs.',
             'Allow an n-qubit tensor operator representation instead of duplicated wire artwork.'],
            ['The reference bracket for moments/gradients need not have an extra output arrow when the estimator and its loss connection already express the dependency.',
             'V1 reference strict-pass flipped under reversal; V2 retained its reference-fail interpretation in both orders. The interpretation is overly rigid, not scientific evidence against the reference.']),
    finding('arxiv-2611.03752-f2', 'LoRA-Patch', 'pass', 'suitable',
            'The vector geometry performs real explanatory work beyond labels: base/suspect directions, perpendicular residual and a steering construction are shown.',
            ['Redraw combines a shared probe/model comparison with a vector diagram and a residual-stream update equation.',
             'Late-layer scope is expressed by the index set and per-layer intervention; the reference expands that into a layer-window drawing.'],
            ['Convey harmful-minus-harmless direction estimation, base anchoring, orthogonal compensation and late-layer residual-stream addition with frozen model weights.',
             'Do not require a copied layer strip if equivalent layer-indexed mathematics makes the operation explicit.'],
            ['A vector/equation hybrid can pass even if it is less pictorial than the reference. Do not award or deduct points merely for publication style.'],
            'Optional later judgment: whether equation density makes the runtime intervention too indirect. This does not require more source labeling.'),
    finding('arxiv-2611.14043-f1', 'ESDCodec', 'fail', 'figure_only_operations_unresolved',
            'The saved redraw has visible clipping/collisions. Its residual branch is also under-explained; the current text cannot uniquely specify the full reference operator graph.',
            ['The q0 label extends beyond its lookup box; feature/guidance connectors cross text.',
             'Reference explicitly subtracts the semantic reconstruction before acoustic RVQ and recombines codes. Redraw sends encoder features straight to a residual-labeled block without that explicit subtraction.',
             'Reference AvgPool is training-only; the prose discusses SSL distillation but never specifies pooling.'],
            ['Convey semantic versus supplementary acoustic coding, training-only SSL supervision, recombination and subband-guided multiscale decoding.',
             'Do not demand AvgPool or the precise subtraction placement as text-grounded requirements until that scope is supplied. Do not call unmentioned reference-only operators scientifically fabricated.'],
            ['The visual 3/4 profile does not override concrete rendering failures.',
             'Residual is a mechanism, not just a block name, but an underspecified brief cannot support a uniquely required operator diagram.']),
    finding('arxiv-2611.04437-f2', 'WiSI wireless improvement', 'fail', 'suitable_with_illustrative_limits',
            'The small trajectory inset is useful, but channel variation and success-versus-timeout are largely reconstructed from prose/equations. Several labels overrun containers.',
            ['Reference contrasts changing rate traces with delivered payload versus timeout and shows selection/retention.',
             'Redraw has an environment inset and an inheritance loop, but no directly comparable delivery/timeout scene.',
             'Rewrite programs to candidates and the empirical-utility text visibly cross container edges.'],
            ['Explain mobility/channel/outcome coupling and how feedback, selection and retention change subsequent programs.',
             'Do not require the exact illustrative upload contents, rate curve, icon, or a duplicated final-program box.'],
            ['Absence of a separate final-program box is not automatically absence of a final retained program. Its semantics may be partial/ambiguous rather than wholly missing.',
             'The independently visible explanatory and legibility failures do not depend on this disputed node/edge penalty.']),
    finding('arxiv-2609.03843-f3', 'ATLAS spacecraft simulation', 'fail', 'brief_missing_reference_specifics',
            'The redraw explains the large feedback loop but buries module behaviors and delays in prose; its connectors also intersect labels.',
            ['Reference uses explicit delay strips, output layers, logging and module topology.',
             'Redraw uses long sensor/function descriptions, without an equivalent direct representation of delays and outputs.',
             'Several reference-only sensor rates/counts and the gyro-to-RelNav arrow are not described in the supplied text.'],
            ['Convey GNC to actuators to dynamics to sensors feedback, software/plant boundaries, stated delays, logging and callbacks.',
             'Do not require unprovided sensor frequencies, counts, DEM handling or the gyro/RelNav dependency.',
             'Unmentioned implementation detail is not proof that the reference science is wrong.'],
            ['Keep this as a human visual-preference anchor, not a V2 test success.',
             'The reference is visually useful but not currently a fully text-reconstructible gold standard.'])
]


EVIDENCE_QUERIES = {
    'pmc-PMC13752573-f1': [('caption', 'Proteolytic shedding'), ('caption', 'working-hypothesis')],
    'pmc-PMC13752564-f3': [('caption', 'depending on the viral infection context')],
    'pmc-PMC13744791-f3': [('caption', 'Candidate readers'), ('caption', 'hypotheses requiring')],
    'pmc-PMC13690664-f7': [('sections', '0.457'), ('sections', '0.875'), ('sections', '0.649')],
    'pmc-PMC13752131-f1': [('caption', 'diffusion-limited'), ('sections', 'it cannot exceed the value of 1'), ('sections', 'does not capture active transport')],
    'arxiv-2611.05483-f1': [('caption', 'shared across all conditions'), ('caption', 'phase differences')],
    'arxiv-2611.03752-f2': [('caption', 'layer-wise refusal directions'), ('caption', 'lightweight patch')],
    'arxiv-2611.14043-f1': [('sections', 'SSL distillation'), ('sections', 'supplementary acoustic information'), ('sections', 'corresponding downsampling features')],
    'arxiv-2611.04437-f2': [('caption', 'time-varying wireless conditions'), ('caption', 'subsequent improvement generations')],
    'arxiv-2609.03843-f3': [('sections', 'Relative Vision-Based Navigation'), ('sections', 'one integration step per GNC cycle')]
}


def source_evidence(fid):
    folder = PILOT / 'rows' / fid
    paper = json.loads((folder / 'source.json').read_text())
    brief = ' '.join((folder / 'brief.md').read_text().split())
    found = []
    for kind, needle in EVIDENCE_QUERIES[fid]:
        candidates = [('Target caption', None, paper['caption'])] if kind == 'caption' else [
            (sec['section'], n, text) for sec in paper['sections'] for n, text in enumerate(sec['paragraphs'], 1)]
        matches = [(name, n, text) for name, n, text in candidates if needle.lower() in text.lower()]
        if not matches:
            raise ValueError(f'missing source support: {fid} / {needle}')
        for name, n, text in matches[:2]:
            found.append({'query': needle, 'section': name, 'paragraph': n, 'quote': text,
                          'whole_paragraph_in_original_brief': ' '.join(text.split()) in brief})
    return found


def hash_inputs():
    paths = [ROOT / 'prompts/generation_task.md']
    for row in json.loads((PILOT / 'index.json').read_text())['rows']:
        paths += [ROOT / row['paths'][key] for key in ('brief', 'rubric')]
        folder = PILOT / 'rows' / row['row_id']
        paths += [folder / 'original.png', folder / 'reference_judge.score.json', folder / 'judge.score.json',
                  PILOT / 'candidates' / row['row_id'] / 'gpt-6.1-sol/s1.svg',
                  PILOT / 'candidates' / row['row_id'] / 'gpt-6.1-sol/s1.png']
    paths += list((PILOT / 'visual_calibration').glob('*/*/report.json'))
    paths += list((PILOT / 'visual_calibration_v2').glob('*/*/report.json'))
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


def controls_audit():
    records = []
    for version in ('visual_calibration', 'visual_calibration_v2'):
        summary = json.loads((PILOT / version / 'summary.json').read_text())
        for row in summary['rows']:
            folder = PILOT / version / row['row_id']
            if 'swap_profiles' not in row:
                continue
            base_map = json.loads((folder / 'base/mapping.json').read_text())
            swap_map = json.loads((folder / 'swap/mapping.json').read_text())
            if not (base_map['A'] == swap_map['B'] and base_map['B'] == swap_map['A']):
                raise ValueError('incorrect reversed-order mapping')
            # Verify targets are the same PNG content, not different diagrams.
            prefix = 'image_' if version == 'visual_calibration' else 'target_'
            for a, b in (('a', 'b'), ('b', 'a')):
                if (folder / 'base' / f'{prefix}{a}.png').read_bytes() != (folder / 'swap' / f'{prefix}{b}.png').read_bytes():
                    raise ValueError('swapped images differ')
            changes = []
            flips = []
            for role, profile in row['profiles'].items():
                alt = row['swap_profiles'][role]
                before = all(x['score'] >= 3 and not x['uncertain'] for x in profile.values())
                after = all(x['score'] >= 3 and not x['uncertain'] for x in alt.values())
                if before != after:
                    flips.append(role)
                for axis in profile:
                    if profile[axis] != alt[axis]:
                        changes.append({'role': role, 'axis': axis,
                                        'score_before': profile[axis]['score'], 'score_after': alt[axis]['score'],
                                        'central_gap_before': profile[axis].get('central_gap'),
                                        'central_gap_after': alt[axis].get('central_gap')})
            records.append({'version': version, 'row_id': row['row_id'], 'image_identity_verified': True,
                            'verdict_flips': flips, 'changes': changes})
    return records


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    before = hash_inputs()
    snapshot = OUT / 'preserved_inputs_sha256.json'
    if snapshot.exists() and json.loads(snapshot.read_text()) != before:
        raise ValueError('saved source artifacts changed since this audit snapshot')
    snapshot.write_text(json.dumps(before, indent=2) + '\n')
    rows = []
    for record in FINDINGS:
        rows.append({**record, 'source_evidence': source_evidence(record['row_id'])})
    # Inspect raw MathML, not just the lossy normalized equation text.
    xml_path = PILOT / 'rows/pmc-PMC13752131-f1/source.xml'
    tree = ET.parse(xml_path)
    eq4 = next(x for x in tree.findall('.//disp-formula') if x.findtext('label') == '(4)')
    if 'max' not in ''.join(eq4.itertext()):
        raise ValueError('Eq. 4 conflict no longer reproduced')
    (OUT / 'toxicokinetics_eq4.xml').write_text(ET.tostring(eq4, encoding='unicode'))
    summary = {'method': 'Current-assistant image/source evidence audit; same model family, not an independent human or second-model validation.',
               'rubric_contract': 'prompts/evidence_audit_contract.md',
               'generation_prompt_changed': False, 'new_drawings_generated': 0, 'additional_model_calls': 0,
               'raw_reports_preserved': True, 'held_out_counts': {s: sum(r['group'] == 'held_out' and r['redraw_verdict'] == s for r in rows) for s in ('pass', 'fail', 'uncertain')},
               'human_anchors_not_counted': sorted(ANCHORS), 'rows': rows, 'order_controls': controls_audit(),
               'order_coverage_limit': 'V1 reverses three pairs; V2 reverses two of eight held-outs. Six V2 held-outs have not been order-swapped. No further subscription calls at the 85% safeguard.',
               'science_limit': 'Checked consistency with supplied papers and visible mechanisms, not experimental replication, medical validation, or proof that the papers themselves are correct.',
               'overall_limit': 'Pass means provisional source-bounded audit pass, not a statistically validated benchmark pass. No new numerical quality scores.'}
    (OUT / 'audit.json').write_text(json.dumps(summary, indent=2, ensure_ascii=False) + '\n')
    lines = ['# Existing-ten evidence audit', '', summary['method'], '',
             'No new drawings, generation-prompt changes, judge calls or external outreach. Raw reports and original briefs remain unchanged.', '',
             '## Eight test comparisons', '', '| Comparison | Redraw | Reference suitability | Evidence |', '| --- | --- | --- | --- |']
    for r in rows:
        if r['group'] == 'held_out':
            lines.append(f'| {r["label"]} | {r["redraw_verdict"].upper()} | {r["reference_status"]} | {r["reason"]} |')
    lines += ['', '## Human calibration examples (not test results)', '']
    for r in rows:
        if r['group'] == 'human_anchor':
            lines.append(f'- **{r["label"]}: {r["redraw_verdict"].upper()}.** {r["reason"]} Reference: {r["reference_status"]}.')
    lines += ['', '## Consistency', '',
              'Saved reverse-order mappings and identical PNG inputs were verified. ER-phagy V2 changes encoding 3→2 and its central-gap flag, but representation stays 1, economy stays 2, and the redraw FAILS in both orders. This is axis sensitivity, not a verdict flip.',
              'The V1 IQP reference pass flips under order reversal; V2 is stable but imposes an unnecessarily literal extra-arrow requirement. The direct evidence audit does not endorse that reference failure.',
              summary['order_coverage_limit'], '',
              '## Source and evaluator flaws', '',
              '- Wheat: the full paper explicitly supports the 0.457 water-to-enzyme effect; the brief omitted the paragraph. Several R-squared/loadings are figure-only. Missing text is not scientific fabrication.',
              '- Lactylation: disconnected reader flow is a real explanatory flaw, but the diagram does not prove the judge\'s invented independent causal-bypass allegation. Preserve the source\'s hypothesis qualifiers.',
              '- ESDCodec: AvgPool and exact semantic-subtraction placement are not uniquely specified in the prose. Visible clipping still fails the redraw; do not blame it for unprovided operator details.',
              '- ATLAS: unprovided sensor rates/counts and the gyro-to-RelNav dependency need text grounding or explicit exemption. They are not proved false by silence.',
              '- Toxicokinetics: raw Eq. 4 uses max(ratio,1), contradicting prose saying the modifier cannot exceed 1. Quarantine this formula requirement; the core two-compartment comparison remains usable.',
              '- Abstract mathematical/flow models can explain mechanisms with boxes, vectors and operator topology. Never replace the weak richness rubric with an automatic no-boxes rule.',
              '- One family supplied drawings and automated judging. Qualitative anchor calibration, limited reversal coverage and no independent human ratings prevent a reliability claim.', '',
              '## What genuinely needs later human judgment', '',
              'Only borderline explanatory immediacy or presentation preference (not factual source lookup), especially mathematical density in toxicokinetics/LoRA and the interpretation of a legitimate statistical path model. No screen review is required now. Missing source support, an internal equation contradiction and repeatable clipping do not need the user to label them.', '',
              summary['science_limit'], '', summary['overall_limit'], '',
              'Per-comparison source quotes, mechanism requirements, image evidence and corrections are in audit.json. Evaluation rules are in prompts/evidence_audit_contract.md. New audit verdicts are overlays; old scores are neither deleted nor silently rewritten.']
    (OUT / 'REPORT.md').write_text('\n'.join(lines) + '\n')
    if before != hash_inputs():
        raise ValueError('audit changed protected scientific artifacts')
    print(json.dumps({'held_out_counts': summary['held_out_counts'], 'protected_artifacts': len(before),
                      'new_model_calls': 0, 'new_drawings': 0, 'order_controls_verified': len(summary['order_controls'])}))


if __name__ == '__main__':
    main()
