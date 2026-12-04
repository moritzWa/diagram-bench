#!/usr/bin/env python3
"""Apply the strict quality formula to saved fidelity scores, not to the UI alone.

Retrospective richness assessments are by the current assistant from saved images.
They are explicit, inspectable calibration inputs, not independent blind ratings.
No generation, network, judge call or modification of historical score files.
"""
import json
import hashlib
from pathlib import Path
import visual_richness as R
import audit_saved_comparisons as A

ROOT, RUN = A.ROOT, A.PILOT
OUT = RUN / 'quality_v1'
# (candidate coverage, retention, reference coverage, candidate evidence, lost explanation, reference evidence)
ASSESSMENTS = {
    'pmc-PMC13752573-f1': (1, 1, 4,
        ['The ligand-form icons depict a small part of the subject; most receptor and outcome content is text in colored cards.'],
        ['Membrane receptor context, cleavage as a change of form, and the spatial downstream biological setting are replaced by labels and connectors.'],
        ['The reference uses ligand forms, membrane/receptor shapes, cleavage scissors, a nuclear boundary and downstream context.']),
    'pmc-PMC13752564-f3': (0, 0, 4,
        ['The three context rows and shared-machinery strip are almost entirely rectangles containing biological descriptions.'],
        ['No graphical cargo enclosure, membrane-associated receptor context, autophagosome or lysosome transformation explains ER-phagy.'],
        ['The reference depicts membrane-associated proteins, enclosed material, autophagosomes and lysosomal degradation.']),
    'pmc-PMC13744791-f3': (1, 1, 4,
        ['A single nucleosome/chromatin sketch sits between predominantly verbal recruitment, enzyme and outcome panels.'],
        ['The transport/nuclear setting, local recruitment and deposition interactions, readers and distinct outcomes are mostly named rather than represented.'],
        ['Despite its routing defect, the reference depicts transport across a membrane, nuclear context, chromatin, enzymes, recruitment determinants and outcomes.']),
    'pmc-PMC13690664-f7': (0, 3, 0,
        ['Depth-ordered root constructs, two colored branches, measurement paths and signed connections convey a statistical model; labels still do most entity description.'],
        ['The picture remains a schematic statistical path graph rather than a rich visual explanation of stem/root mechanisms.'],
        ['The reference is also primarily a labeled statistical path model; it contains no substantial pictorial explanation of the physical plant mechanism.']),
    'pmc-PMC13752131-f1': (1, 2, 2,
        ['Paired arterial/venous networks and one nested brain exchange provide limited visual explanation; most compartments remain generic labeled boxes.'],
        ['The reference’s tissue/blood compartment structure, portal flow and explicit bidirectional BBB exchange are reduced to simpler boxes and labels.'],
        ['The reference uses compartment tables, flow arrows and a BBB division; it too has limited illustrative richness.']),
    'arxiv-2611.05483-f1': (0, 1, 3,
        ['Both panels are primarily text and formula boxes. The deployment sequence has no explicit qubit wires or measurement graphics.'],
        ['The reference’s condition examples, sampled bitstrings, multiwire circuit and measurement symbols are largely replaced by prose.'],
        ['Condition examples, colored states, circuit wires/gates, measurement symbols and sampled bitstrings provide substantial visual explanation.']),
    'arxiv-2611.03752-f2': (1, 2, 4,
        ['One small vector sketch is surrounded by model descriptions, equations and a textual runtime-intervention strip.'],
        ['Network/probe imagery, activation matrices and the explicit residual-stream layer-window depiction are replaced by prose/equations.'],
        ['The reference combines model/probe forms, activation matrices, vector geometry and layer-wise residual-stream injection.']),
    'arxiv-2611.14043-f1': (1, 1, 4,
        ['A few waveform glyphs, code circles and trapezoid shapes appear, but quantization and decoding are mostly explained by labeled boxes and equations.'],
        ['The reference’s waveform, latent, code and explicit arithmetic representations are largely replaced by text.'],
        ['Waveforms, latent channels, code symbols, arithmetic junctions and a multiscale decoding structure visually express the signal transformations.']),
    'arxiv-2611.04437-f2': (1, 1, 4,
        ['The scene shows an agent trajectory, walls/obstacles and radio propagation paths, but it is small and carries no signal-strength or timeout encoding.',
         'The program-stage topology is mostly prose and equations.'],
        ['Rate/time behavior, delivery versus timeout and contrasting candidate outcomes remain largely textual rather than visibly contrasted as in the reference.'],
        ['The reference combines an agent/channel scene, rate-time contrasts, payload outcomes and program-selection imagery.']),
    'arxiv-2609.03843-f3': (0, 1, 3,
        ['Almost the entire redraw consists of prose-filled module boxes and explanatory annotations.'],
        ['The compact visual delay/output layers, sensor grouping and immediate system structure of the reference are buried in textual descriptions.'],
        ['Although still schematic, the reference visibly encodes delays, output layers, sensor grouping, logging and a compact feedback loop.'])
}


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(value, indent=2, ensure_ascii=False) + '\n'
    if path.exists() and path.read_text() != text:
        old = path.read_bytes()
        digest = hashlib.sha256(old).hexdigest()
        relative = path.relative_to(RUN)
        archive = OUT / 'assessment_history' / relative.parent / (relative.name + '.' + digest[:12] + '.json')
        archive.parent.mkdir(parents=True, exist_ok=True)
        if not archive.exists():
            archive.write_bytes(old)
    path.write_text(text)


def main():
    protected = A.hash_inputs()
    index = json.loads((RUN / 'index.json').read_text())['rows']
    audit = {r['row_id']: r for r in json.loads((RUN / 'independent_audit/audit.json').read_text())['rows']}
    OUT.mkdir(parents=True, exist_ok=True)
    baseline = OUT / 'historical_summary.json'
    if not baseline.exists():
        baseline.write_bytes((RUN / 'summary.json').read_bytes())
    results = []
    for row in index:
        fid = row['row_id']
        coverage, retention, reference_coverage, evidence, missing, ref_evidence = ASSESSMENTS[fid]
        folder = RUN / 'rows' / fid
        reports = {
            'candidate': dict(version=R.VERSION, coverage_level=coverage, reference_retention_level=retention,
                              visible_evidence=evidence, missing_visual_explanation=missing, uncertain=False),
            'reference': dict(version=R.VERSION, coverage_level=reference_coverage, reference_retention_level=4,
                              visible_evidence=ref_evidence,
                              missing_visual_explanation=[] if reference_coverage == 4 else
                              ['The reference itself has limited visual richness; it is not automatically a perfect visual target.'], uncertain=False)}
        pair = {'row_id': fid, 'group': audit[fid]['group'], 'source_caveat': audit[fid]['reference_status']}
        for kind, old_name in [('candidate', 'judge.score.json'), ('reference', 'reference_judge.score.json')]:
            report = reports[kind]
            report['assessment_method'] = ('Sonnet 5.5 low-effort visual-richness assessment of saved images; '
                                           'selected evaluator, not independent human validation')
            picture = (RUN / 'candidates' / fid / 'gpt-6.1-sol/s1.png' if kind == 'candidate' else folder / 'original.png')
            reference = folder / 'original.png'
            report.update(image_sha256=hashlib.sha256(picture.read_bytes()).hexdigest(),
                          reference_image=str(reference.relative_to(ROOT)),
                          reference_image_sha256=hashlib.sha256(reference.read_bytes()).hexdigest())
            R.validate(report)
            prior = json.loads((folder / old_name).read_text())
            quality = R.apply(prior, report)
            quality.update(retrospective_calibration=True, benchmark_validated=False,
                           source_caveat=audit[fid]['reference_status'],
                           scientific_score_caveat='Fidelity component is preserved from the historical pilot; audited source/evaluator issues remain.')
            save(OUT / fid / (kind + '.richness.json'), report)
            save(OUT / fid / (kind + '.score.json'), quality)
            # The normal score.py CLI reads this report and applies the SAME
            # formula. These are new files, never overwrites of historical scores.
            target = (RUN / 'candidates' / fid / 'gpt-6.1-sol' / 's1.judge_visual_richness.json'
                      if kind == 'candidate' else folder / 'original.judge_visual_richness.json')
            save(target, report)
            pair[kind] = {k: quality[k] for k in ('graded_score', 'fidelity_score', 'fidelity_pass',
                                                 'visual_richness_factor', 'visual_richness_pass', 'flawless_pass')}
            pair[kind].update(coverage_level=report['coverage_level'], reference_retention_level=report['reference_retention_level'],
                              visible_evidence=report['visible_evidence'], missing_visual_explanation=report['missing_visual_explanation'])
        results.append(pair)
    summary = {'score_policy': R.VERSION, 'formula': 'fidelity_score * min(coverage_factor, reference_retention_factor)',
               'coverage_factors': R.COVERAGE_FACTORS, 'reference_retention_factors': R.RETENTION_FACTORS,
               'assessment_method': 'Sonnet 5.5 low-effort subscription evaluation of saved images, selected after the November 17 comparison. Not independent human validation.',
               'selected_evaluator': 'anthropic/claude-sonnet-5-5#low',
               'selection_basis': 'runs/subscription_10/cheap_judge_comparison/REPORT.md',
               'candidate_prompt_changed': False, 'generation_prompt_version_of_saved_outputs': 'v1',
               'new_drawings_generated': 0, 'new_judge_calls': 0,
               'benchmark_validated': False, 'rows': results,
               'candidate_visual_passes': sum(r['candidate']['visual_richness_pass'] for r in results),
               'candidate_overall_passes': sum(r['candidate']['flawless_pass'] for r in results),
               'human_anchor_ids': sorted(A.ANCHORS)}
    save(OUT / 'summary.json', summary)
    lines = ['# Strict visual-richness scoring', '',
             'This changes the actual scoring formula, not just pass/fail labels or presentation.', '',
             '**Final score = historical content/flaw score × min(absolute richness factor, reference-retention factor).**', '',
             'Text/boxes: ×0.10. Token illustration: ×0.20. Partial depiction: ×0.40. Substantial: ×0.70. Rich: ×1.00.',
             'Reference-retention factors: ×0.10 / ×0.25 / ×0.50 / ×0.80 / ×1.00. Use the smaller factor, not both multiplied together.', '',
             '| Comparison | Old redraw score | Factor | New redraw score | New reference score |',
             '| --- | ---: | ---: | ---: | ---: |']
    for r in results:
        c, ref = r['candidate'], r['reference']
        lines.append(f'| {r["row_id"]} | {c["fidelity_score"]:.2f} | {c["visual_richness_factor"]:.2f} | **{c["graded_score"]:.2f}** | {ref["graded_score"]:.2f} |')
    lines += ['', 'All ten redraws currently fail the visual-richness requirement. BAFF/ATLAS remain calibration anchors, not held-out test successes.',
              'These levels/factors are an explicit strictness policy chosen for this benchmark, not empirically fitted human weights.',
              'The richness inputs come from the selected Sonnet 5.5 evaluator. Haiku was rejected because it overrated text-heavy drawings. Sonnet’s WiSI order reversal remains unreliable and is not treated as validation.',
              'The standard score.py CLI now requires a visual-richness report for a final score. Missing/uncertain reports yield an unscored result, never the old high score.',
              'Old fidelity scores, drawings, generation prompts and raw judgments are preserved. Source-grounding issues still qualify scientific interpretation. Weak references also receive low absolute richness scores.']
    (OUT / 'REPORT.md').write_text('\n'.join(lines) + '\n')
    if protected != A.hash_inputs():
        raise ValueError('historical scientific artifacts changed')
    print(json.dumps({'policy': R.VERSION, 'rescored': len(results), 'visual_passes': summary['candidate_visual_passes'],
                      'scores': {r['row_id']: r['candidate']['graded_score'] for r in results},
                      'historical_artifacts_preserved': len(protected)}))


if __name__ == '__main__':
    main()
