#!/usr/bin/env python3
"""Build a server-free audit page from saved pilot artifacts. No model calls."""
import html
import json
from pathlib import Path
from visual_richness import COVERAGE_NAMES

ROOT = Path(__file__).resolve().parent.parent
RUN = ROOT / 'runs/subscription_10'


def esc(value):
    return html.escape(str(value), quote=True)


def flaws(score):
    entries = []
    for flaw in score.get('flaws', []):
        quote = flaw.get('image_quote') or ''
        explanation = flaw.get('explanation') or ''
        entries.append(f'<li><strong>{esc(flaw.get("severity", ""))} · {esc(flaw.get("type", "").replace("_", " "))}</strong>'
                       f'<p>{esc(explanation)}</p><blockquote>{esc(quote)}</blockquote></li>')
    return '<ul class="findings">' + ''.join(entries) + '</ul>' if entries else '<p>No counted flaws.</p>'


VISUAL_AXES = {'representation': 'Depicts the subject', 'relationships': 'Explains relationships',
               'semantic_encoding': 'Meaningful visual encoding', 'explanatory_economy': 'Explains without prose'}


def visual_panel(record, kind):
    if not record:
        return '<div class="visual-profile muted">Visual assessment pending.</div>'
    if record.get('human_anchor'):
        return ('<div class="visual-profile"><div class="visual-heading">Human calibration example</div>'
                f'<p class="muted">{esc(record["anchor_note"])}</p><p class="muted">Used to calibrate the evaluator, not counted as a successful prediction. No numeric grade assigned.</p></div>')
    profile = record['profiles'][kind]
    rows = ''.join(f'<li>{label}: {profile[axis]["score"]}/4</li>' for axis, label in VISUAL_AXES.items())
    note = '<p class="flag">Order-sensitive result. Do not treat it as stable.</p>' if record.get('order_sensitive') else ''
    return (f'<div class="visual-profile"><div class="visual-heading">Unvalidated automated profile (historical)</div>'
            f'<ul>{rows}</ul>{note}</div>')


def visual_evidence(record, kind):
    if not record:
        return '<p>Assessment pending.</p>'
    if record.get('human_anchor'):
        return '<p>' + esc(record['anchor_note']) + '</p><p>The initial blind rubric did not reliably capture this preference. V1 reports are retained under visual_calibration; these anchors are excluded from V2 held-out counts.</p>'
    entries = []
    for axis, label in VISUAL_AXES.items():
        entry = record['profiles'][kind][axis]
        gap = f'<p><strong>Gap:</strong> {esc(entry["gap"])}</p>' if entry['gap'] else ''
        uncertain = ' · uncertain' if entry['uncertain'] else ''
        if entry.get('central_gap'):
            uncertain += ' · central explanatory gap'
        entries.append(f'<li><strong>{label}: {entry["score"]}/4{uncertain}</strong><p>{esc(entry["evidence"])}</p>{gap}</li>')
    if 'swap_profiles' in record:
        swapped = ' · '.join(f'{label}: {record["swap_profiles"][kind][axis]["score"]}/4' for axis, label in VISUAL_AXES.items())
        entries.append(f'<li><strong>Reversed-order check</strong><p>{esc(swapped)}</p></li>')
    return '<ul class="findings">' + ''.join(entries) + '</ul>'


def main():
    index = json.loads((RUN / 'index.json').read_text())
    results = json.loads((RUN / 'summary.json').read_text())
    by_id = {r['row_id']: r for r in results['results']}
    visual_path = RUN / 'visual_calibration/summary.json'
    visual = json.loads(visual_path.read_text()) if visual_path.exists() else {'rows': [], 'controls': []}
    visual_by_id = {r['row_id']: r for r in visual['rows']}
    audit_path = RUN / 'independent_audit/audit.json'
    audit = json.loads(audit_path.read_text()) if audit_path.exists() else None
    audit_by_id = {r['row_id']: r for r in audit['rows']} if audit else {}
    quality_path = RUN / 'quality_v1/summary.json'
    quality = json.loads(quality_path.read_text()) if quality_path.exists() else None
    quality_by_id = {r['row_id']: r for r in quality['rows']} if quality else {}
    audit_intro = ''
    if audit:
        counts = audit['held_out_counts']
        audit_intro = (f'<p class="intro"><strong>Eight test pairs: {counts["fail"]} clear failures, {counts["uncertain"]} unresolved, '
                       f'{counts["pass"]} provisionally acceptable but not validated.</strong> '
                       'BAFF and ATLAS stay separate as human anchors. Old reference failures include missing brief text and overly literal judgments, not only faulty science. '
                       'Source lookup is not a user-labeling task. Order reversal was tested on only two V2 held-outs; ER-phagy’s failure is stable despite one changing axis. '
                       'No new model calls or drawings were used for this evidence audit.</p>')
    v2_path = RUN / 'visual_calibration_v2/summary.json'
    if v2_path.exists():
        v2 = json.loads(v2_path.read_text())
        visual_by_id = {r['row_id']: r for r in v2['rows']}
        anchor_notes = {
            'pmc-PMC13752573-f1': 'Moritz preferred the reference: membrane/receptor forms, cleavage and spatial biological context do more explanatory work than labeled pathway cards.',
            'arxiv-2609.03843-f3': 'Moritz preferred the reference: compact topology, groupings and delay/output treatments explain the architecture more directly than prose-heavy panels.'}
        for fid in v2['human_anchor_ids']:
            visual_by_id[fid] = {'human_anchor': True, 'anchor_note': anchor_notes[fid]}
    cards = []
    for n, row in enumerate(index['rows'], 1):
        fid = row['row_id']
        folder = RUN / 'rows' / fid
        result = by_id[fid]
        explanation = visual_by_id.get(fid)
        audit_row = audit_by_id.get(fid)
        quality_row = quality_by_id.get(fid)
        source = json.loads((folder / 'source.json').read_text())
        original = json.loads((folder / 'reference_judge.score.json').read_text())
        candidate = json.loads((folder / 'judge.score.json').read_text())
        rubric = json.loads((folder / 'rubric.json').read_text())
        brief = (folder / 'brief.md').read_text().replace('<!-- BRIEF START -->', '').replace('<!-- BRIEF END -->', '').strip()
        flag = result['reference_audit_required']
        ref_path = f'rows/{fid}/original.png'
        gen_path = f'candidates/{fid}/gpt-6.1-sol/s1.png'
        assert (RUN / ref_path).is_file() and (RUN / gen_path).is_file()
        badge = '<span class="flag">Judging not validated</span>'
        audit_banner = ''
        audit_detail = ''
        if audit_row:
            group = 'Human calibration anchor (not a test)' if audit_row['group'] == 'human_anchor' else 'Held-out comparison'
            display_verdict = {'fail': 'FAIL · redraw not acceptable', 'pass': 'PROVISIONAL · not a validated pass',
                               'uncertain': 'UNRESOLVED · no fair quality verdict'}[audit_row['redraw_verdict']]
            verdict_class = 'failure' if audit_row['redraw_verdict'] == 'fail' else 'flag'
            badge = f'<span class="{verdict_class}">' + esc(display_verdict) + '</span>'
            audit_banner = (f'<div class="visual-profile audit-verdict {verdict_class}"><strong>{esc(display_verdict)}</strong>'
                            f'<span class="muted"> · {group}</span><p>{esc(audit_row["reason"])}</p>'
                            f'<p class="muted">Reference: {esc(audit_row["reference_status"].replace("_", " "))}. '
                            'This audit does not rewrite the saved automated ratings.</p></div>')
            sections = []
            for key, label in [('image_evidence', 'Visible evidence'), ('mechanism_requirements', 'Source-grounded requirements'),
                               ('evaluator_corrections', 'Evaluator corrections')]:
                entries = ''.join(f'<li>{esc(text)}</li>' for text in audit_row[key])
                sections.append(f'<h3>{label}</h3><ul class="findings">{entries}</ul>')
            audit_detail = ('<details><summary>Source / scientific evidence audit</summary>' + ''.join(sections) +
                            '<p class="muted">Later user judgment: ' + esc(audit_row['later_user_judgment']) +
                            '</p><p><a href="independent_audit/REPORT.md">Full text audit</a> · '
                            '<a href="independent_audit/audit.json">Exact paper quotations</a></p></details>')
        images = []
        for kind, label, path, score, passed in [('reference', 'Published reference', ref_path, result['reference_score'], result['reference_pass']),
                                                 ('candidate', 'Sol redraw · low effort', gen_path, result['candidate_score'], result['candidate_pass'])]:
            image_note = ''
            if quality_row:
                q = quality_row[kind]
                category = COVERAGE_NAMES[q['coverage_level']]
                image_note = (f'<div class="quality-grade" data-kind="{kind}" data-score="{q["graded_score"]}">'
                              f'<strong>{q["graded_score"]:g}/100</strong> · {esc(category)}'
                              f'<p class="muted">Content/flaw component × {q["visual_richness_factor"]:.2f} richness factor. '
                              'Selected Sonnet 5.5 assessment; source caveats still apply.</p></div>')
                if kind == 'candidate':
                    image_note += '<p class="failure">FAIL · visual-richness requirement not met.</p>'
            elif kind == 'candidate' and audit_row:
                if audit_row['redraw_verdict'] == 'fail':
                    image_note = '<p class="failure">FAIL: the saved audit rejects this redraw. Historical scores below do not override that.</p>'
                else:
                    image_note = '<p class="muted">Not a validated benchmark pass. See the evidence audit.</p>'
            images.append(f'<section class="comparison"><div class="image-title"><strong>{label}</strong></div>'
                          + image_note +
                          f'<button class="image-button" data-image="{esc(path)}" aria-label="Enlarge {label}">'
                          f'<img loading="lazy" src="{esc(path)}" alt="{esc(label)} for {esc(row["title"])}"></button></section>')
        items = ''.join(f'<li><strong>{esc(i["id"])} · {esc(i["description"])}</strong>'
                        f'<p class="muted">Missing: {esc(i["severity_if_missing"])} · Wrong: {esc(i["severity_if_wrong"])}</p>'
                        f'<blockquote>{esc(i["brief_quote"])}</blockquote></li>' for i in rubric['content_items'])
        history = ('<details class="retired-ratings"><summary>Retired automated ratings · not accepted quality scores</summary>'
                   '<p>These outputs are preserved for reproducibility. The evaluator was too permissive and failed human sanity checks. '
                   'Neither the old numeric scores nor green-looking fractions establish visual quality.</p>'
                   f'<p>Legacy reference content/flaw result: {result["reference_score"]:g}/100. '
                   f'Legacy redraw content/flaw result: {result["candidate_score"]:g}/100. These are not overall diagram-quality scores.</p>'
                   '<div class="pair findings-pair"><section>' + visual_panel(explanation, 'reference') +
                   visual_evidence(explanation, 'reference') + '</section><section>' + visual_panel(explanation, 'candidate') +
                   visual_evidence(explanation, 'candidate') + '</section></div></details>')
        if quality_row:
            q = quality_row['candidate']
            badge = f'<span class="failure">RICHNESS FAIL · {q["graded_score"]:g}/100</span>'
            reasons = ' '.join(q['missing_visual_explanation'])
            audit_banner = ('<div class="visual-profile audit-verdict failure"><strong>New strict score applied</strong>'
                            f'<p>{esc(reasons)}</p><p class="muted">'
                            f'Previous content/flaw score {q["fidelity_score"]:g} × richness factor {q["visual_richness_factor"]:.2f} '
                            f'= {q["graded_score"]:g}. These are explicit scoring penalties, not just new labels.</p></div>')
        cards.append(f'''<article id="row-{n}" data-flag="{str(flag).lower()}" data-id="{esc(fid)}">
<header class="row-heading"><div class="eyebrow">{n:02d} / 10 · {esc(row['field'])} · {esc(fid)}</div>
<div class="heading-line"><h2>{esc(row['title'])}</h2>{badge}</div>
<a href="{esc(source['url'])}" target="_blank" rel="noopener">Paper source ↗</a></header>
<div class="audit-tools">{audit_banner}</div>
<div class="pair">{''.join(images)}</div>
<div class="audit-tools">
{audit_detail}
{history}
<details><summary>Judge findings · reference ({len(original.get('flaws', []))}) / redraw ({len(candidate.get('flaws', []))})</summary>
<div class="pair findings-pair"><section><h3>Reference findings</h3>{flaws(original)}</section><section><h3>Redraw findings</h3>{flaws(candidate)}</section></div></details>
<details><summary>Generation brief</summary><pre>{esc(brief)}</pre></details>
<details><summary>Rubric · {len(rubric['content_items'])} items</summary><ol class="findings">{items}</ol></details>
<details><summary>Your audit note</summary><label for="note-{n}">Saved in this browser only. Export notes to share them.</label><textarea id="note-{n}" data-note="{esc(fid)}" placeholder="What looks wrong? Is the brief missing a fact, or is the judge mistaken?"></textarea></details>
</div></article>''')
    output = '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Ten-diagram pilot · audit</title><style>
:root{font-family:Inter,ui-sans-serif,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;color:#182026;background:#f4f5f6;font-size:15px;line-height:1.5}
*{box-sizing:border-box}body{margin:0}main{max-width:1800px;margin:auto;padding:36px 28px 80px}h1{font-size:32px;letter-spacing:-1px;margin:0 0 8px}h2{font-size:21px;line-height:1.3;letter-spacing:-.3px;margin:5px 0 12px;max-width:1100px}h3{font-size:16px}a{color:#235b9a;text-decoration:none}a:hover{text-decoration:underline}.intro{max-width:1000px;color:#52606b;margin:0 0 16px}.warning{background:#fff5dc;border-left:3px solid #c98a12;padding:12px 16px;margin:20px 0;color:#684c18;max-width:1200px}nav{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:22px 0 28px}button{font:inherit;cursor:pointer}.control{padding:8px 14px;border:1px solid #ccd2d8;border-radius:999px;background:white;color:#34424e}.control.active{background:#182b3d;color:white;border-color:#182b3d}.export{margin-left:auto}.status{font-size:13px;color:#5e6c76}article{background:white;border:1px solid #dfe3e7;border-radius:12px;margin-bottom:28px;overflow:hidden;scroll-margin-top:20px}.row-heading{padding:23px 24px 18px}.eyebrow{color:#71808b;font-size:12px;font-weight:600;letter-spacing:.04em}.heading-line{display:flex;align-items:start;gap:20px;justify-content:space-between}.flag,.quiet{white-space:nowrap;font-size:12px;font-weight:600;margin-top:7px}.flag{color:#9a5c08}.quiet{color:#678274}.pair{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr)}.comparison{min-width:0;padding:0 20px 24px}.comparison+.comparison{border-left:1px solid #e4e8ec}.image-title{display:flex;justify-content:space-between;gap:8px;font-size:13px;padding:10px 4px 16px}.image-title span{color:#677480;white-space:nowrap}.image-button{padding:0;display:block;width:100%;border:0;background:#fff;text-align:center}.image-button img{display:block;width:100%;height:auto;max-height:770px;object-fit:contain;object-position:top}.image-button:hover{outline:2px solid #a7c1da;outline-offset:3px}.audit-tools{padding:0 24px 18px}details{border-top:1px solid #e7ebef;padding:12px 0}summary{cursor:pointer;color:#526171;font-size:13px;font-weight:600}details[open]>summary{margin-bottom:18px}.findings-pair{gap:30px}.findings{padding-left:20px;font-size:13px}.findings li{margin-bottom:20px}.findings strong{font-weight:600}.findings p{margin:6px 0}.findings blockquote{margin:8px 0;border-left:2px solid #d6dee6;padding-left:12px;color:#6e7c88}.muted,label{color:#6e7c88;font-size:13px}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f6f8fa;padding:18px;font:13px/1.65 ui-monospace,monospace;max-height:600px;overflow:auto}textarea{display:block;resize:vertical;width:100%;min-height:110px;padding:12px;margin-top:10px;border:1px solid #cbd3db;border-radius:4px;font:14px/1.5 inherit}dialog{border:0;border-radius:12px;padding:16px;max-width:96vw;max-height:96vh;background:white;box-shadow:0 20px 80px #0005}dialog::backdrop{background:#101923c9}dialog img{display:block;max-width:calc(96vw - 32px);max-height:calc(96vh - 80px);width:auto;height:auto}dialog .close{display:block;margin:0 0 10px auto;border:0;background:#eef1f4;padding:7px 14px;border-radius:4px;color:#34424e}footer{color:#788692;font-size:12px;margin:24px 0}article[hidden]{display:none}
@media(max-width:850px){main{padding:20px 12px}.pair{grid-template-columns:1fr}.comparison+.comparison{border-left:0;border-top:1px solid #e4e8ec;padding-top:12px}.heading-line{display:block}.flag,.quiet{display:block;margin:0 0 10px}.export{margin-left:0}.row-heading,.audit-tools{padding-left:16px;padding-right:16px}}
.visual-profile{background:#f4f7fa;padding:12px 14px;margin-bottom:16px}.visual-heading{font-size:13px;font-weight:650;margin-bottom:9px}.visual-axis{display:grid;grid-template-columns:minmax(130px,1fr) 72px 30px;gap:10px;align-items:center;font-size:12px;color:#526171;margin:4px 0}.visual-axis meter{width:72px;height:12px}.visual-axis strong{font-variant-numeric:tabular-nums;font-weight:600}.image-title{flex-wrap:wrap}.visual-profile .flag{white-space:normal}
.failure{color:#b42318;font-size:13px;font-weight:650}.audit-verdict{border-left:3px solid #9a5c08}.audit-verdict.failure{background:#fff4f2;border-left-color:#b42318;font-weight:400}.audit-verdict p{color:#34424e}.heading-line>.failure{margin-top:7px;max-width:280px}
.quality-grade{padding:12px 0 16px;font-size:14px}.quality-grade>strong{font-size:24px;letter-spacing:-.5px}.quality-grade p{margin:5px 0 0}
</style><main><h1>Ten diagrams, side by side</h1><p class="intro">Published reference on the left. Sol’s SVG redraw on the right. Click any image to enlarge it. These saved drawings used the original v1 prompt and have not been regenerated. A <a href="../../prompts/generation_task_v2.md">v2 prompt</a> adds one generic visual-explanation instruction for future runs.</p>
<div class="warning"><strong>The automated quality scorer is not reliable enough to use.</strong> It gave high scores to text-heavy summaries that do not adequately depict their subject. Those numbers and profiles are retired into collapsed history, not presented as quality grades. The primary result is now the explicit evidence audit. One decorative or explanatory icon does not rescue an otherwise prose-filled process diagram. No generator prompt or drawing was changed.</div>
''' + audit_intro + '''
<nav><button class="control active" data-filter="all">All 10</button><button class="control" data-filter="flagged">4 legacy reference flags</button><span class="status" id="count">Showing 10 diagrams</span><button class="control export" id="export">Export audit notes</button></nav>
''' + '\n'.join(cards) + '''<footer>Saved pilot artifacts only. No model calls, network requests or background server. Notes stay in this browser until you export them.</footer></main>
<dialog id="zoom"><button class="close" id="close">Close</button><img id="zoom-image" alt="Enlarged diagram"></dialog>
<script>
const key='diagram-bench-subscription-10-audit-v1';let notes={};try{notes=JSON.parse(localStorage.getItem(key)||'{}')}catch(e){}
document.querySelectorAll('[data-note]').forEach(el=>{el.value=notes[el.dataset.note]||'';el.addEventListener('input',()=>{notes[el.dataset.note]=el.value;try{localStorage.setItem(key,JSON.stringify(notes))}catch(e){document.getElementById('count').textContent='Browser storage unavailable. Export notes before closing.'}})});
document.querySelectorAll('[data-filter]').forEach(el=>el.addEventListener('click',()=>{document.querySelectorAll('[data-filter]').forEach(b=>b.classList.toggle('active',b===el));let count=0;document.querySelectorAll('article').forEach(row=>{row.hidden=el.dataset.filter==='flagged'&&row.dataset.flag!=='true';if(!row.hidden)count++});document.getElementById('count').textContent='Showing '+count+' diagrams'}));
const dialog=document.getElementById('zoom');document.querySelectorAll('[data-image]').forEach(el=>el.addEventListener('click',()=>{document.getElementById('zoom-image').src=el.dataset.image;dialog.showModal()}));document.getElementById('close').addEventListener('click',()=>dialog.close());dialog.addEventListener('click',e=>{if(e.target===dialog)dialog.close()});
document.getElementById('export').addEventListener('click',()=>{const blob=new Blob([JSON.stringify({pilot:'subscription_10',exported_at:new Date().toISOString(),notes},null,2)],{type:'application/json'});const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download='diagram-pilot-audit-notes.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)});
</script></html>'''
    path = RUN / 'overview.html'
    if quality:
        start = output.index('<div class="warning">')
        end = output.index('</div>', start) + len('</div>')
        output = (output[:start] + '<div class="warning"><strong>Strict visual-richness scoring is now applied in the scoring code.</strong> '
                  'Final score = content/flaw score × the lower of absolute visual-richness and reference-retention factors. '
                  'Text-and-box summaries retain at most 10%, token illustrations 20%, partial visual explanation 40%. '
                  'Correct labels cannot compensate for a visually impoverished drawing. Sonnet 5.5 is the selected evaluator after the Haiku comparison; it is not independent human validation. '
                  'WiSI receives token-illustration credit for its small scene, not a higher automatic pass. '
                  'No saved drawings or their original v1 prompts changed.</div>' + output[end:])
        if audit_intro:
            output = output.replace(audit_intro, '<p class="intro"><strong>All ten redraws fail the new visual-richness requirement.</strong> '
                                'BAFF and ATLAS remain calibration anchors, separate from the eight test comparisons. '
                                'Earlier source/structure passes are not overall quality passes. Scientific source and evaluator caveats remain in the audit details. '
                                '<a href="quality_v1/REPORT.md">Formula, factors and old/new scores</a>.</p>')
    path.write_text(output)
    print(path)


if __name__ == '__main__':
    main()
