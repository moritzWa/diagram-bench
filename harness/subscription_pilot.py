#!/usr/bin/env python3
"""Ten-row subscription-only pilot. No API fallback; serial, resumable calls.

Run with uv run --with beautifulsoup4 --with lxml python harness/subscription_pilot.py
Subcommands: prepare, run, report. Paid API keys are never read.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'harness'))
import generate as G
import judge as J
import score as S
import visual_richness as R
import pilot_sources as P

OUT = ROOT / 'runs/subscription_10'
MODEL = 'gpt-6.1-sol'
# Fixed before any candidate output is generated. One figure per paper, varied
# subjects/complexities. A diagnostic pilot, not a representative leaderboard.
IDS = ['pmc-PMC13752573-f1', 'pmc-PMC13752564-f3', 'pmc-PMC13744791-f3',
       'pmc-PMC13690664-f7', 'pmc-PMC13752131-f1', 'arxiv-2611.05483-f1',
       'arxiv-2611.03752-f2', 'arxiv-2611.14043-f1', 'arxiv-2611.04437-f2',
       'arxiv-2609.03843-f3']


def save(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + '.tmp')
    temp.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + '\n')
    temp.replace(path)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def quota():
    proc = subprocess.run([sys.executable, str(ROOT / 'subscription_test/usage_snapshot.py')],
                          capture_output=True, text=True, timeout=30)
    if proc.returncode:
        raise RuntimeError('Cannot verify subscription quota; stopping before model call')
    data = json.loads(proc.stdout)
    with (OUT / 'quota.jsonl').open('a') as f:
        f.write(json.dumps({'at': datetime.now(timezone.utc).isoformat(), **data}) + '\n')
    limits = data.get('rate_limit') or {}
    windows = [limits.get(k) or {} for k in ('primary_window', 'secondary_window')]
    if not limits.get('allowed') or limits.get('limit_reached') or any(w.get('used_percent', 100) >= 85 for w in windows if w):
        raise RuntimeError('Subscription unavailable or >=85% used; preserving at least 15% headroom')
    return data


def call(folder, name, prompt, images=(), effort='low', system_prefix='', neutral_image_paths=False):
    """Exact-input disk reuse + provider usage evidence, never blind retries.

    Cache key includes model, effort, wrapper/config and image BYTES. Resume
    rejects changed inputs. Serial calls avoid concurrent cold-prefix writes.
    Provider cache hits are measured, not assumed or invented as API markers.
    """
    config = ROOT / 'subscription_test/opencode_clean/opencode.jsonc'
    wrapper = ROOT / 'subscription_test/run_opencode_model.py'
    fingerprint = {'model': MODEL, 'effort': effort, 'prompt': prompt,
                          'images': [sha(Path(p).read_bytes()) for p in images],
                          'config': sha(config.read_bytes()), 'wrapper': sha(wrapper.read_bytes())}
    key_input = {**fingerprint, 'cache_context': 'stable-empty-cwd-v1'}
    if system_prefix:
        key_input['system_prefix_sha256'] = sha(system_prefix.encode())
    if neutral_image_paths:
        key_input['image_filenames'] = [str(Path(path).resolve()) for path in images]
    key = sha(json.dumps(key_input, sort_keys=True).encode())
    # Explicit compatibility for the five preserved first-row smoke calls. They
    # used identical scientific prompts/images, but a random cwd and no cache key.
    old_wrapper = OUT / 'toolchain/run_opencode_model_initial.py'
    old_key = sha(json.dumps({**fingerprint, 'wrapper': sha(old_wrapper.read_bytes())}, sort_keys=True).encode()) if old_wrapper.exists() else None
    stable_wrapper = OUT / 'toolchain/run_opencode_model_stable_cwd.py'
    stable_key = sha(json.dumps({**key_input, 'wrapper': sha(stable_wrapper.read_bytes())}, sort_keys=True).encode()) if stable_wrapper.exists() and not system_prefix else None
    prefix_wrapper = OUT / 'toolchain/run_opencode_model_system_prefix.py'
    prefix_key = sha(json.dumps({**key_input, 'wrapper': sha(prefix_wrapper.read_bytes())}, sort_keys=True).encode()) if prefix_wrapper.exists() else None
    receipt = folder / (name + '.receipt.json')
    reply = folder / (name + '.reply.txt')
    if receipt.exists():
        prior = json.loads(receipt.read_text())
        legacy_smoke = ((folder.name == IDS[0] and prior['input_sha256'] == old_key) or
                        (folder.name == IDS[1] and prior['input_sha256'] == stable_key) or
                        (folder.name == IDS[2] and prior['input_sha256'] == prefix_key))
        if prior['input_sha256'] != key and not legacy_smoke:
            raise RuntimeError(f'Inputs changed for {name}; refusing stale reuse or silent overwrite')
        if prior['status'] == 'ok' and reply.exists() and sha(reply.read_bytes()) == prior['reply_sha256']:
            return reply.read_text()
        raise RuntimeError(f'Previous {name} failed/interrupted. Inspect receipt before explicit retry')
    quota()
    folder.mkdir(parents=True, exist_ok=True)
    prompt_path = folder / (name + '.prompt.txt')
    prompt_path.write_text(prompt)
    record = {'input_sha256': key, 'status': 'started', 'model': 'openai/' + MODEL,
              'effort': effort, 'paid_api_charge_usd': 0, 'cache_context': 'stable-empty-cwd-v1',
              'at': datetime.now(timezone.utc).isoformat()}
    if system_prefix:
        record['system_prefix_sha256'] = sha(system_prefix.encode())
    if neutral_image_paths:
        record['neutral_image_paths'] = True
    save(receipt, record)
    command = [sys.executable, str(wrapper), '--provider', 'openai', '--model', MODEL,
               '--effort', effort, '--prompt-file', str(prompt_path), '--out', str(reply), '--timeout', '900',
               '--neutral-cwd', str(OUT / 'neutral_cwd'), '--cache-key', 'diagram-bench-pilot-' + folder.name]
    if system_prefix:
        prefix_path = folder / 'shared_judge_prefix.txt'
        if prefix_path.exists() and prefix_path.read_text() != system_prefix:
            raise RuntimeError('Shared judge prefix changed within a row')
        prefix_path.write_text(system_prefix)
        command += ['--system-prefix-file', str(prefix_path)]
    for image in images:
        command += ['--image', str(image)]
    proc = subprocess.run(command, capture_output=True, text=True, timeout=1150)
    usage_path = reply.with_suffix('.usage.json')
    usage = json.loads(usage_path.read_text()) if usage_path.exists() else {}
    record.update(status='ok' if proc.returncode == 0 else 'error', returncode=proc.returncode,
                  usage=usage, error=proc.stderr[-1500:] if proc.returncode else None)
    if proc.returncode == 0:
        record['reply_sha256'] = sha(reply.read_bytes())
    save(receipt, record)
    print(f'{folder.name}/{name}: {record["status"]}, input={usage.get("input_tokens")}, cache_read={usage.get("cache_read")}', flush=True)
    if proc.returncode:
        raise RuntimeError('Subscription call failed; no fallback or automatic retry: ' + record['error'])
    return reply.read_text()


def json_reply(text):
    return json.loads(re.sub(r'^```(?:json)?\s*|\s*```$', '', text.strip()))


def prepare():
    from PIL import Image
    frozen = json.loads((ROOT / 'browser/frozen_selection.json').read_text())
    records = {f['id']: f for f in frozen['figures']}
    rows = []
    for fid in IDS:
        f = records[fid]
        if f['license'] not in ('CC-BY-4.0', 'CC-BY-SA-4.0', 'CC0-1.0'):
            raise ValueError('unapproved source license')
        folder = OUT / 'rows' / fid
        folder.mkdir(parents=True, exist_ok=True)
        url = (f'https://www.ebi.ac.uk/europepmc/webservices/rest/{f["pmcid"]}/fullTextXML'
               if f['source'] == 'pmc' else f'https://arxiv.org/html/{f["arxiv_id"]}')
        raw_path = folder / ('source.xml' if f['source'] == 'pmc' else 'source.html')
        if not raw_path.exists():
            req = urllib.request.Request(url, headers={'User-Agent': 'diagram-bench research pilot'})
            with urllib.request.urlopen(req, timeout=60) as response:
                raw = response.read(15_000_001)
            if len(raw) > 15_000_000:
                raise ValueError('source too large')
            raw_path.write_bytes(raw)
        paper = P.article(raw_path.read_bytes(), f['source'], f['fig_no'])
        # Refuse a different version/figure silently matching the same number.
        caption_words = set(re.findall(r'\w+', f['caption'].lower()))
        extracted_words = set(re.findall(r'\w+', paper['caption'].lower()))
        if len(caption_words & extracted_words) / max(1, len(caption_words)) < .65:
            raise ValueError('source caption mismatch for ' + fid)
        image = ROOT / 'browser' / f['image']
        if 'thumb' in image.name:
            raise ValueError('thumbnail-only reference: ' + fid)
        with Image.open(image) as im:
            w, h = im.size
            reference = folder / 'reference.png'
            if not reference.exists():
                im.convert('RGB').save(reference)
        save(folder / 'source.json', {**paper, 'url': url, 'raw_sha256': sha(raw_path.read_bytes()), 'figure': f})
        rows.append({'row_id': fid, 'field': f['field'], 'title': f['title'], 'license': f['license'],
                     'canvas': {'width': 1600, 'height': round(1600 * h / w)},
                     'paths': {'figure': str(reference.relative_to(ROOT)),
                               'brief': str((folder / 'brief.md').relative_to(ROOT)),
                               'rubric': str((folder / 'rubric.json').relative_to(ROOT))},
                     'complexity': {'headline_eligible': True, 'screened_complexity': f['complexity']}})
        print(f'Prepared source {fid}: {len(paper["sections"])} sections', flush=True)
    save(OUT / 'index.json', {'rows': rows, 'cohort_sha256': frozen['cohort_sha256'],
                             'note': 'Fixed ten-row diagnostic subset, not representative; no human final approval implied.'})


def rubric(row, folder):
    paper = json.loads((folder / 'source.json').read_text())
    selected = P.cited_sections(paper, paper['figure']['fig_no'])
    md = (ROOT / 'prompts/rubric_writer.md').read_text()
    pass1, pass2 = md.split('## Pass 2: rubric pass', 1)
    system1 = J.md_block(pass1.replace('### System prompt', '## System prompt'), 'System prompt', 'text')
    prompt1 = system1 + '\n\ndiagram_id: ' + row['row_id'] + '\nSELECTED: ' + json.dumps(selected) + '\nPAPER:\n'
    prompt1 += '## Abstract\n' + paper['abstract'] + '\n## Target caption\n' + paper['caption']
    for sec in paper['sections']:
        prompt1 += '\n## ' + sec['section'] + '\n' + '\n\n'.join(f'[{i}] {p}' for i, p in enumerate(sec['paragraphs'], 1))
    prompt1 += '\nReturn JSON only. Section names must include their S-number identifiers. ORIGINAL is attached.'
    ref = ROOT / row['paths']['figure']
    needed = json_reply(call(folder, 'sections', prompt1, [ref]))
    if needed.get('diagram_id') != row['row_id']:
        raise ValueError('section pass diagram id mismatch')
    brief = P.build(paper, selected, needed['needed_sections'])
    brief_path = ROOT / row['paths']['brief']
    brief_path.write_text('<!-- BRIEF START -->\n' + brief.rstrip() + '\n<!-- BRIEF END -->\n')
    system2 = J.md_block(pass2.replace('### System prompt', '## System prompt'), 'System prompt', 'text')
    schema = json.loads(J.md_block(pass2.replace('### Output JSON Schema', '## Output JSON Schema'), 'Output JSON Schema', 'json'))
    prompt2 = system2 + '\n\nPILOT OVERRIDE: Comprehension scoring is removed. Return questions: [] and zero question counts. '
    prompt2 += 'Do not pad to a target item count. Keep all supported figure facts; report actual complexity.\n'
    prompt2 += 'diagram_id: ' + row['row_id'] + '\nfield: ' + row['field'] + '\nBRIEF:\n' + brief
    prompt2 += '\nNEEDED_SECTIONS:\n' + json.dumps(needed['needed_sections'])
    prompt2 += '\nOUTPUT JSON SCHEMA:\n' + json.dumps(schema) + '\nORIGINAL is attached. Return JSON only.'
    raw_rubric = call(folder, 'rubric', prompt2, [ref])
    try:
        rub = json_reply(raw_rubric)
        errors = rubric_errors(rub, schema, row['row_id'], needed['needed_sections'], brief)
    except json.JSONDecodeError as ex:
        rub = None
        errors = [f'Invalid JSON at line {ex.lineno}, column {ex.colno}: {ex.msg}']
    if errors:
        save(folder / 'rubric.validation_errors.json', errors)
        repair_prompt = (prompt2 + '\n\nThe previous rubric failed local validation. Correct these errors, '
                         'keeping all valid supported items. Copy quotes literally from the BRIEF; do not '
                         'combine or paraphrase passages into a quote. Remove an unsupported item rather '
                         'than invent support, and update every reference to any removed ID. Return the '
                         'complete corrected JSON. This is the only correction attempt.\nERRORS:\n' +
                         json.dumps(errors) + '\nPREVIOUS JSON:\n' + (json.dumps(rub) if rub is not None else raw_rubric))
        rub = json_reply(call(folder, 'rubric_repair_1', repair_prompt, [ref]))
        errors = rubric_errors(rub, schema, row['row_id'], needed['needed_sections'], brief)
        if errors:
            save(folder / 'rubric_repair_1.validation_errors.json', errors)
            raise ValueError('rubric still invalid after one correction: ' + str(errors))
    save(ROOT / row['paths']['rubric'], rub)
    return rub


def rubric_errors(rub, schema, diagram_id, needed_sections, brief):
    # Use full jsonschema validation (the legacy helper omits const/minItems).
    import jsonschema
    try:
        jsonschema.validate(rub, schema)
    except jsonschema.ValidationError as ex:
        return [str(ex)[:1500]]
    errors = []
    if rub['diagram_id'] != diagram_id or rub['needed_sections'] != needed_sections or rub['questions']:
        errors.append('rubric identity, needed sections or disabled questions mismatch')
    ids = [item['id'] for item in rub['content_items']]
    if len(ids) != len(set(ids)):
        errors.append('duplicate rubric IDs')
    for item in rub['content_items'] + rub['contradiction_checks']:
        if P.norm(item['brief_quote']) not in P.norm(brief):
            errors.append('rubric quote not in brief: ' + item['id'])
        refs = [item.get('source'), item.get('target')] + item.get('members', []) + item.get('item_ids', [])
        if any(ref not in ids for ref in refs if ref is not None):
            errors.append('rubric contains unknown item reference: ' + item['id'])
    for check in [rub['reading_structure']['main_flow']] + rub['reading_structure']['peer_sets'] + rub['reading_structure']['focal_items']:
        if any(i not in ids for i in check['item_ids']):
            errors.append('unknown reading structure item')
        if check['item_ids'] and (not check['brief_quote'] or P.norm(check['brief_quote']) not in P.norm(brief)):
            errors.append('reading structure lacks supported quote')
    return errors


def run(limit):
    rows = json.loads((OUT / 'index.json').read_text())['rows'][:limit]
    for row in rows:
        folder = OUT / 'rows' / row['row_id']
        rub = rubric(row, folder)
        base = OUT / 'candidates' / row['row_id'] / MODEL / 's1'
        base.parent.mkdir(parents=True, exist_ok=True)
        # This frozen pilot remains the original task. Future v2 generations
        # belong to a separate output tree, not a relabeling of these ten.
        prompt = G.build_prompt(G.load_task_template('v1'), row, G.FLOOR_PX, G.SUB_FLOOR_PX)
        text = call(folder, 'generate', prompt)
        svg = G.extract_svg(text)
        status = G.format_check(svg, row['canvas']['width'], row['canvas']['height'])
        save(base.with_suffix('.json'), {'row': row['row_id'], 'model': MODEL, 'format_status': status,
                                        'route': 'opencode subscription', 'effort': 'low', 'sample': 1})
        if status != 'ok':
            raise ValueError('candidate format failure: ' + status)
        if not base.with_suffix('.svg').exists():
            base.with_suffix('.svg').write_text(svg)
        command = [sys.executable, str(Path.home() / '.claude/scripts/heavy-job.py'), '--wait', '--',
                   'uv', 'run', '--quiet', '--with', 'playwright', 'python', 'harness/render.py',
                   '--index', str(OUT / 'index.json'), '--file', str(base.with_suffix('.svg')), '--row', row['row_id']]
        if not base.with_suffix('.metrics.json').exists():
            subprocess.run(command, cwd=ROOT, check=True, timeout=1200)
        # Published reference first warms the exact judge system/brief/rubric
        # prefix before the generated candidate, with no parallel cold writes.
        for name, candidate_base, metrics in [('reference_judge', folder / 'original', False), ('judge', base, True)]:
            prior_path = folder / (name + '.receipt.json')
            prior = json.loads(prior_path.read_text()) if prior_path.exists() else None
            neutral_paths = prior is None or prior.get('neutral_image_paths', False)
            if not metrics and not candidate_base.with_suffix('.png').exists():
                from PIL import Image
                with Image.open(ROOT / row['paths']['figure']) as im:
                    im.convert('RGB').resize((row['canvas']['width'], row['canvas']['height'])).save(candidate_base.with_suffix('.png'))
            cand = {'row_meta': row, 'rubric': rub, 'base': candidate_base, 'png': candidate_base.with_suffix('.png')}
            messages, ctx = J.flaw_request(cand, J.load_prompts())
            blocks = messages[-1]['content']
            # Keep literal shared text first. Original/generator identity is
            # absent from the prompt. Image content differs after this prefix.
            judge_prompt = messages[0]['content'] + '\n\n' + blocks[0]['text']
            # flaw_request already limits/mutates crop assignments in the text;
            # use its attached image blocks to preserve the exact order.
            import base64
            images = []
            for i, block in enumerate(blocks[1:]):
                path = folder / (f'input_image_{i}.png' if neutral_paths else f'{name}_image_{i}.png')
                data = base64.b64decode(block['image_url']['url'].split(',', 1)[1])
                if not path.exists() or path.read_bytes() != data:
                    path.write_bytes(data)
                images.append(path)
            prefix = ''
            if prior is None or prior.get('system_prefix_sha256'):
                prefix, suffix = judge_prompt.split(J.CACHE_CUT, 1)
                judge_prompt = J.CACHE_CUT + suffix
            reply = call(folder, name, judge_prompt, images, effort='medium', system_prefix=prefix,
                         neutral_image_paths=neutral_paths)
            rep = json_reply(reply)
            repairs = []
            schema = J.load_prompts()['flaws']['schema']
            J.repair(rep, schema, schema, '$', repairs)
            errors = J.validate_flaw_report(rep, schema, ctx)
            if errors:
                save(folder / (name + '.validation_errors.json'), errors)
                raise ValueError('invalid judge report; no silent retry: ' + str(errors[:4]))
            result = S.score_candidate('ok', {MODEL: rep}, {}, rub, brief_text(row),
                                       json.loads(base.with_suffix('.metrics.json').read_text()) if metrics else None,
                                       row['canvas']['width'])
            result['status'] = 'scored_flaws_only'
            save(folder / (name + '.score.json'), S.strip_private(result))
            richness_path = candidate_base.parent / (candidate_base.name + '.judge_visual_richness.json')
            richness = json.loads(richness_path.read_text()) if richness_path.exists() else None
            if richness is not None:
                R.verify_images(richness, candidate_base.with_suffix('.png'), ROOT)
            # This is the final candidate score. The row-level file above is
            # retained as the historical content/flaw component only.
            save(candidate_base.parent / (candidate_base.name + '.score.json'),
                 S.strip_private(R.apply(result, richness)))
            save(candidate_base.parent / (candidate_base.name + '.judge_flaws_' + MODEL + '.json'),
                 {'status': 'ok', 'parsed': rep, 'judge': MODEL, 'repairs': repairs, 'route': 'opencode subscription'})
        report()


def brief_text(row):
    return G.brief_text(ROOT / row['paths']['brief'])


def report():
    receipts = [json.loads(p.read_text()) for p in OUT.glob('rows/*/*.receipt.json')]
    diagnostics = [json.loads(p.read_text()) for p in OUT.glob('cache*_probe.reply.usage.json')]
    results = []
    for row in json.loads((OUT / 'index.json').read_text())['rows']:
        folder = OUT / 'rows' / row['row_id']
        if not (folder / 'judge.score.json').exists():
            continue
        candidate = json.loads((folder / 'judge.score.json').read_text())
        reference = json.loads((folder / 'reference_judge.score.json').read_text())
        results.append({'row_id': row['row_id'], 'title': row['title'],
                        'candidate_score': candidate['graded_score'], 'candidate_pass': candidate['flawless_pass'],
                        'reference_score': reference['graded_score'], 'reference_pass': reference['flawless_pass'],
                        'reference_audit_required': not reference['flawless_pass']})
    summary = {'calls': len(receipts), 'successful': sum(r['status'] == 'ok' for r in receipts),
               'paid_api_charge_usd': 0, 'subscription_usage_not_free_compute': True,
               'cache_read_tokens': sum((r.get('usage') or {}).get('cache_read') or 0 for r in receipts),
               'input_tokens': sum((r.get('usage') or {}).get('input_tokens') or 0 for r in receipts),
               'output_tokens': sum((r.get('usage') or {}).get('output_tokens') or 0 for r in receipts),
               'completed_rows': [p.parent.name for p in (OUT / 'rows').glob('*/judge.score.json')],
               'diagnostic_calls': len(diagnostics),
               'diagnostic_input_tokens': sum(d.get('input_tokens') or 0 for d in diagnostics),
               'diagnostic_output_tokens': sum(d.get('output_tokens') or 0 for d in diagnostics),
               'diagnostic_cache_read_tokens': sum(d.get('cache_read') or 0 for d in diagnostics),
               'results': results,
               'raw_candidate_passes': sum(r['candidate_pass'] for r in results),
               'reference_audit_required': [r['row_id'] for r in results if r['reference_audit_required']],
               'note': 'One low-effort Sol candidate per row; one medium-effort Sol judge. Reference calibration also judged. Not a model ranking.'}
    summary['uncached_input_tokens'] = summary['input_tokens']
    summary['total_input_tokens_including_cache_and_diagnostics'] = (summary['input_tokens'] + summary['cache_read_tokens'] +
                                                                   summary['diagnostic_input_tokens'] + summary['diagnostic_cache_read_tokens'])
    audit_path = OUT / 'independent_audit/audit.json'
    if audit_path.exists():
        audit = json.loads(audit_path.read_text())
        summary['evidence_audit'] = {'held_out_counts': audit['held_out_counts'],
                                     'human_anchors_not_counted': audit['human_anchors_not_counted'],
                                     'path': 'independent_audit/audit.json',
                                     'qualification': audit['overall_limit']}
    quality_path = OUT / 'quality_v1/summary.json'
    quality = json.loads(quality_path.read_text()) if quality_path.exists() else None
    if quality:
        summary['quality_score_policy'] = quality['score_policy']
        summary['quality_results'] = quality['rows']
        summary['quality_overall_passes'] = quality['candidate_overall_passes']
    save(OUT / 'summary.json', summary)
    lines = ['# Subscription pilot results', '', f'{len(results)}/10 rows scored. Paid API charges: $0.', '',
             'These are diagnostic single-judge scores, not validated leaderboard results. Rows whose published reference fails need audit before use.', '',
             '| Row | Sol score | Sol pass | Reference score | Reference pass |',
             '| --- | ---: | --- | ---: | --- |']
    for r in results:
        lines.append(f'| {r["row_id"]} | {r["candidate_score"]} | {r["candidate_pass"]} | {r["reference_score"]} | {r["reference_pass"]} |')
    if audit_path.exists():
        audit_lines = ['## Later source/pixel evidence audit', '',
                       'These audit verdicts are separate overlays; the legacy numeric scores below remain unchanged.',
                       'Eight test comparisons: **3 provisional passes, 4 failures, 1 uncertain**. BAFF and ATLAS are human calibration anchors, not additional test successes.', '',
                       '| Test comparison | Audit verdict | Reason |', '| --- | --- | --- |']
        for r in audit['rows']:
            if r['group'] == 'held_out':
                audit_lines.append(f'| {r["label"]} | {r["redraw_verdict"].upper()} | {r["reason"]} |')
        audit_lines += ['', audit['order_coverage_limit'], '', audit['science_limit'], '',
                        'Full supporting quotations, evaluator corrections and preserved-artifact hashes are under independent_audit/.', '',
                        '## Original automated results (preserved)', '']
        lines = lines[:2] + audit_lines + lines[2:]
    lines += ['', f'Cache-read tokens reported by benchmark calls: {summary["cache_read_tokens"]:,}. Hits are not guaranteed.',
              f'Benchmark calls: {len(receipts)}. Small-output cache diagnostics: {len(diagnostics)}.',
              '', 'Quota belongs to the whole account. Changes in the account usage percentage cannot be attributed solely to this pilot.',
              '', 'See README.md for cache transport variants, rejected rubrics and the protocol. The first three rows used earlier transport variants. Image attachment filenames also included reference/candidate hints; blind judging is not yet proven. Do not publish these scores.']
    if quality:
        qlines = ['## Current strict quality scores', '',
                  '**Score = content/flaw component × min(absolute richness factor, reference-retention factor).**',
                  'Text/boxes retain at most 10%; token illustration 20%; partial visual explanation 40%. All ten redraws fail the richness requirement.',
                  'The saved-image richness levels are retrospective current-assistant assessments, not independent blind validation. The earlier source-audit pass labels below are not current overall quality passes.', '',
                  '| Comparison | Old content/flaw component | Factor | New quality score |', '| --- | ---: | ---: | ---: |']
        for r in quality['rows']:
            c = r['candidate']
            qlines.append(f'| {r["row_id"]} | {c["fidelity_score"]:.2f} | {c["visual_richness_factor"]:.2f} | **{c["graded_score"]:.2f}** |')
        qlines += ['', 'Full assessments and reference scores: quality_v1/. Original scientific inputs and raw reports are preserved.', '']
        lines = lines[:2] + qlines + lines[2:]
    (OUT / 'RESULTS.md').write_text('\n'.join(lines) + '\n')
    print(json.dumps(summary), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['prepare', 'run', 'report'])
    parser.add_argument('--limit', type=int, default=10)
    args = parser.parse_args()
    if not 1 <= args.limit <= 10:
        parser.error('limit must be 1..10')
    OUT.mkdir(parents=True, exist_ok=True)
    if args.command == 'prepare':
        prepare()
    elif args.command == 'run':
        run(args.limit)
    else:
        report()
