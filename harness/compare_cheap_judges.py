#!/usr/bin/env python3
"""Subscription-only Haiku/Sonnet comparison of SAVED diagrams, never draws.

30 maximum assessment calls: 10 pairs + 2 order + 1 repeat + 2 positive controls per model.
No API credentials, purchases, tools, reference-score hints or model-name hints
are passed to the judge. Reuses the existing neutral image copies.
"""
import argparse
import hashlib
import json
import statistics
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
import visual_richness as R
import audit_saved_comparisons as A

ROOT = Path(__file__).resolve().parent.parent
RUN = ROOT / 'runs/subscription_10'
OUT = RUN / 'cheap_judge_comparison'
WRAPPER = ROOT / 'subscription_test/run_opencode_model.py'
NATIVE = Path.home() / '.local/share/opencode-v2/bin/native/opencode-dev'
MODELS = ('claude-haiku-5-5', 'claude-sonnet-5-5')
CONTROLS = ('pmc-PMC13752564-f3', 'arxiv-2611.04437-f2')
POSITIVES = ('pmc-PMC13752573-f1', 'arxiv-2611.05483-f1')
ANCHORS = {'pmc-PMC13752573-f1', 'arxiv-2609.03843-f3'}
REVIEWED = 'arxiv-2611.04437-f2'


def inspected_sleep_failure(receipt):
    return (receipt.get('status') == 'error' and
            'computer slept' in str((receipt.get('usage') or {}).get('error', '')).lower())


def observed_attempt_units():
    # Conservatively count each exported assistant turn; a transport reconnect
    # may produce more than one turn inside a single wrapper assessment.
    total = 0
    for path in OUT.glob('*/*/*/receipt.json'):
        r = json.loads(path.read_text())
        total += max(1, len((r.get('usage') or {}).get('assistant_models') or []))
    return total


def sha(value):
    return hashlib.sha256(value).hexdigest()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + '.tmp')
    temp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n')
    temp.replace(path)


def account_ready(account):
    if account.get('status') != 200 or not isinstance(account.get('seven_day'), dict):
        return False
    for key in ('seven_day', 'five_hour', 'seven_day_sonnet'):
        window = account.get(key)
        if window is not None and (not isinstance(window, dict) or window.get('utilization', 100) >= 85):
            return False
    return True


def quota():
    result = subprocess.run(['bun', str(ROOT / 'subscription_test/claude_usage_snapshot.ts')],
                            capture_output=True, text=True, timeout=110)
    if result.returncode:
        raise RuntimeError('Cannot verify Claude subscription quota; no model call made')
    snapshot = json.loads(result.stdout)
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / 'quota.jsonl').open('a') as f:
        f.write(json.dumps(snapshot) + '\n')
    if not any(account_ready(a) for a in snapshot.get('accounts', [])):
        raise RuntimeError('Claude accounts unavailable or >=85% used; defer until a verified reset')
    return snapshot


def verify_subscription_connection():
    # Export is captured in memory; never log the secret values or save output.
    proc = subprocess.run([str(NATIVE), 'auth', 'export', 'anthropic'], capture_output=True, text=True, timeout=30)
    if proc.returncode:
        raise RuntimeError('Cannot verify subscription-only connection')
    active = [a for a in json.loads(proc.stdout) if a.get('active')]
    if len(active) != 1 or active[0].get('value', {}).get('type') != 'external':
        raise RuntimeError('Anthropic active connection is not the external Claude subscription; refusing API use')


def jobs(rows):
    for model in MODELS:
        for row in rows:
            yield model, row, 'base'
        for row in rows:
            if row['row_id'] in CONTROLS:
                yield model, row, 'swap'
        yield model, next(r for r in rows if r['row_id'] == REVIEWED), 'repeat'
        for row in rows:
            if row['row_id'] in POSITIVES:
                yield model, row, 'positive'


def request(row, variant):
    folder = RUN / 'visual_calibration' / row['row_id'] / 'base'
    mapping = json.loads((folder / 'mapping.json').read_text())
    images = [folder / 'image_a.png', folder / 'image_b.png']
    roles = {'reference': next(label for label, kind in mapping.items() if kind == 'reference'),
             'candidate': next(label for label, kind in mapping.items() if kind == 'candidate')}
    if variant == 'swap':
        images.reverse()
        roles = {kind: 'B' if label == 'A' else 'A' for kind, label in roles.items()}
    if variant == 'positive':
        ref_letter = roles['reference'].lower()
        other_letter = 'b' if ref_letter == 'a' else 'a'
        # Existing reversed-order copy of the SAME published image. Two distinct
        # neutral paths avoid attachment deduplication; no image is created.
        copy = RUN / 'visual_calibration' / row['row_id'] / 'swap' / f'image_{other_letter}.png'
        reference = folder / f'image_{ref_letter}.png'
        if reference.read_bytes() != copy.read_bytes():
            raise ValueError('positive-control source image mismatch')
        images = [reference, copy]
        roles = {'reference': 'A', 'candidate': 'B'}
    scope = json.loads((RUN / 'rows' / row['row_id'] / 'source.json').read_text())
    policy = (ROOT / 'prompts/judge_visual_richness.md').read_text().split('## Applied scoring policy', 1)[0]
    prefix = ('Assess informative visual richness, not scientific correctness. Do not infer the drawing model. '
              'The supplied source caption defines scope, not an exact artwork requirement.\n\n' + policy)
    prompt = (f'Reference: image {roles["reference"]}. Candidate: image {roles["candidate"]}. '
              'Judge the candidate only. Return the specified JSON, not a numeric overall score. '
              'Use one or two short localized observations in each evidence list. Keep the response under 180 words.\n'
              'SOURCE CAPTION:\n' + scope['caption'])
    return prefix, prompt, images


def assess(model, row, variant):
    prefix, prompt, images = request(row, variant)
    folder = OUT / model / row['row_id'] / variant
    folder.mkdir(parents=True, exist_ok=True)
    fingerprint = sha(json.dumps({'model': model, 'effort': 'low', 'system': prefix, 'prompt': prompt,
                                  'images': [sha(p.read_bytes()) for p in images],
                                  'image_paths': [str(p) for p in images], 'wrapper': sha(WRAPPER.read_bytes()),
                                  'clean_config': sha((ROOT / 'subscription_test/opencode_clean/opencode.jsonc').read_bytes())},
                                 sort_keys=True).encode())
    receipt_path = folder / 'receipt.json'
    if receipt_path.exists():
        receipt = json.loads(receipt_path.read_text())
        if receipt['input_sha256'] != fingerprint:
            raise RuntimeError('Judge inputs changed; use a versioned comparison directory')
        report_path = folder / 'report.json'
        if receipt['status'] == 'ok' and report_path.exists() and sha(report_path.read_bytes()) == receipt['report_sha256']:
            return
        raise RuntimeError('Previous attempt incomplete/failed; inspect it before an explicit retry')
    quota()
    verify_subscription_connection()
    if observed_attempt_units() >= 30:
        raise RuntimeError('Observed assessment-attempt budget exhausted; no further call made')
    (folder / 'system.txt').write_text(prefix)
    (folder / 'prompt.txt').write_text(prompt)
    receipt = {'input_sha256': fingerprint, 'status': 'started', 'model': 'anthropic/' + model,
               'effort': 'low', 'started_at': datetime.now(timezone.utc).isoformat(), 'paid_api_charge_usd': 0}
    save(receipt_path, receipt)
    command = [sys.executable, str(WRAPPER), '--provider', 'anthropic', '--model', model, '--effort', 'low',
               '--prompt-file', str(folder / 'prompt.txt'), '--system-prefix-file', str(folder / 'system.txt'),
               '--out', str(folder / 'reply.txt'), '--neutral-cwd', str(OUT / 'neutral_cwd'), '--timeout', '300']
    # No OpenAI-specific cache key in Anthropic request bodies. Measure actual hits.
    for image in images:
        command += ['--image', str(image)]
    proc = subprocess.run(command, capture_output=True, text=True, timeout=550)
    usage_path = folder / 'reply.usage.json'
    usage = json.loads(usage_path.read_text()) if usage_path.exists() else {}
    receipt.update(returncode=proc.returncode, usage=usage)
    try:
        if proc.returncode:
            raise ValueError('Subscription wrapper returned failure (see usage.json); no fallback accepted')
        expected = 'anthropic/' + model
        if not usage.get('assistant_models') or any(x != expected for x in usage['assistant_models']):
            raise ValueError('Answering model identity mismatch')
        raw = (folder / 'reply.txt').read_text().strip()
        if raw.startswith('```json\n') and raw.endswith('\n```'):
            raw = raw[8:-4]
        report = R.validate(json.loads(raw))
        save(folder / 'report.json', report)
        receipt.update(status='ok', report_sha256=sha((folder / 'report.json').read_bytes()))
    except (ValueError, KeyError) as error:
        receipt.update(status='error', error=str(error))
        save(receipt_path, receipt)
        raise RuntimeError('Invalid judge result; no automatic retry') from error
    save(receipt_path, receipt)
    print(f'{model} {row["row_id"]} {variant}: coverage={report["coverage_level"]} retention={report["reference_retention_level"]} '
          f'output={usage.get("output_tokens")} cache={usage.get("cache_read")}', flush=True)


def summarize():
    baseline_path = OUT / 'calibration_baseline.json'
    baseline = {r['row_id']: r for r in json.loads((baseline_path if baseline_path.exists() else RUN / 'quality_v1/summary.json').read_text())['rows']}
    models = []
    for model in MODELS:
        receipts = [json.loads(p.read_text()) for p in (OUT / model).glob('*/*/receipt.json')]
        comparisons, controls, positives = [], [], []
        for folder in sorted((OUT / model).glob('*/base')):
            if not (folder / 'report.json').exists():
                continue
            fid = folder.parent.name
            report = json.loads((folder / 'report.json').read_text())
            target = baseline[fid]['candidate']
            comparisons.append({'row_id': fid, 'group': 'original_human_anchor' if fid in ANCHORS else
                                 'later_human_reviewed_WiSI' if fid == REVIEWED else 'other_pilot_case',
                                'coverage': report['coverage_level'], 'retention': report['reference_retention_level'],
                                'reference_assessment_coverage': target['coverage_level'],
                                'reference_assessment_retention': target['reference_retention_level'],
                                'visual_gate_pass': report['coverage_level'] >= 3 and report['reference_retention_level'] >= 3 and not report['uncertain'],
                                'quality_score_upper_bound_without_fidelity': None if report['uncertain'] else round(100 * min(R.COVERAGE_FACTORS[report['coverage_level']], R.RETENTION_FACTORS[report['reference_retention_level']]), 2),
                                'evidence': report['visible_evidence'], 'missing': report['missing_visual_explanation'],
                                'uncertain': report['uncertain']})
            for variant in ('swap', 'repeat'):
                p = folder.parent / variant / 'report.json'
                if p.exists():
                    alt = json.loads(p.read_text())
                    controls.append({'row_id': fid, 'variant': variant,
                                     'coverage_delta': alt['coverage_level'] - report['coverage_level'],
                                     'retention_delta': alt['reference_retention_level'] - report['reference_retention_level'],
                                     'uncertainty_changed': alt['uncertain'] != report['uncertain']})
            positive = folder.parent / 'positive/report.json'
            if positive.exists():
                p = json.loads(positive.read_text())
                positives.append({'row_id': fid, 'coverage': p['coverage_level'], 'retention': p['reference_retention_level'],
                                  'control_pass': p['coverage_level'] >= 3 and p['reference_retention_level'] == 4 and not p['uncertain']})
        usages = [r.get('usage', {}) for r in receipts]
        successful = [r.get('usage', {}) for r in receipts if r['status'] == 'ok']
        models.append({'model': model, 'calls': len(receipts), 'valid_base_cases': len(comparisons),
                       'errors': sum(r['status'] != 'ok' for r in receipts), 'comparisons': comparisons, 'controls': controls,
                       'host_sleep_errors': sum(inspected_sleep_failure(r) for r in receipts),
                       'observed_assistant_turns': sum(max(1, len((r.get('usage') or {}).get('assistant_models') or [])) for r in receipts),
                       'positive_controls': positives,
                       'uncached_input_tokens': sum(u.get('input_tokens') or 0 for u in usages),
                       'cache_read_tokens': sum(u.get('cache_read') or 0 for u in usages),
                       'output_tokens': sum(u.get('output_tokens') or 0 for u in usages),
                       'reasoning_tokens': sum(u.get('reasoning_tokens') or 0 for u in usages),
                       'cache_write_tokens': sum(u.get('cache_write') or 0 for u in usages),
                       'seconds': round(sum(u.get('seconds') or 0 for u in usages), 1),
                       'successful_seconds': round(sum(u.get('seconds') or 0 for u in successful), 1),
                       'median_successful_seconds': statistics.median(u['seconds'] for u in successful if u.get('seconds') is not None) if successful else None,
                       'exact_agreement_with_provisional_levels': sum(c['coverage'] == c['reference_assessment_coverage'] and
                             c['retention'] == c['reference_assessment_retention'] for c in comparisons),
                       'mean_absolute_level_difference': round(statistics.mean(abs(c[k] - c['reference_assessment_' + k])
                             for c in comparisons for k in ('coverage', 'retention')), 3) if comparisons else None})
    amendment_path = OUT / 'execution_amendment.json'
    amendment = json.loads(amendment_path.read_text()) if amendment_path.exists() else None
    summary = {'models': models, 'paid_api_charge_usd': 0, 'new_drawings_generated': 0,
               'observed_assistant_turns': observed_attempt_units(), 'execution_amendment': amendment,
               'planned_calls': 30, 'status': 'complete' if all(m['calls'] == 15 and not m['errors'] for m in models) else 'prepared_or_partial',
               'note': 'Agreement is against provisional retrospective assessments, not independent human ground truth. '
                       'Two original human anchors and later-reviewed WiSI are reported separately. No automatic judge selection or extrapolated quota cost.'}
    summary['common_valid_case_ids'] = sorted(set.intersection(*[
        {r['row_id'] for r in model['comparisons']} for model in models]))
    if (amendment and summary['observed_assistant_turns'] == 30 and
            models[0]['calls'] == 14 and models[0]['errors'] == models[0]['host_sleep_errors'] == 1 and
            models[1]['calls'] == 15 and models[1]['errors'] == 0):
        summary['status'] = 'completed_with_documented_host_sleep_gaps'
    save(OUT / 'summary.json', summary)
    lines = ['# Lower-tier judge comparison', '', summary['note'], '',
             '| Model | Valid base cases | Calls | Input uncached | Input cached | Output | Seconds |',
             '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for m in models:
        lines.append(f'| {m["model"]} | {m["valid_base_cases"]} | {m["calls"]} | {m["uncached_input_tokens"]} | '
                     f'{m["cache_read_tokens"]} | {m["output_tokens"]} | {m["seconds"]} |')
    lines += ['', 'No inference is authorized above the 85% subscription safeguard. Both models are subscription-only.',
              'These are candidate evaluators, not extra drawing models. No new SVGs or renders are created. Neither model becomes the chosen judge automatically.']
    (OUT / 'REPORT.md').write_text('\n'.join(lines) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['prepare', 'run', 'report'])
    parser.add_argument('--model', action='append', choices=MODELS,
                        help='Run a selected model only; all models remain in the fixed comparison plan')
    parser.add_argument('--resume-inspected-sleep', action='store_true',
                        help='Preserve host-sleep failure without retry and omit Haiku repeat to keep attempt budget')
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    rows = json.loads((RUN / 'index.json').read_text())['rows']
    plan = [{'model': m, 'row_id': r['row_id'], 'variant': v} for m, r, v in jobs(rows)]
    manifest = {'jobs': plan, 'source_image_paths_only': True, 'models': list(MODELS),
                'current_drawing_prompt_version': 'v1', 'judge_policy': R.VERSION,
                'judge_prompt_sha256': sha((ROOT / 'prompts/judge_visual_richness.md').read_bytes()),
                'calibration_baseline_sha256': sha((RUN / 'quality_v1/summary.json').read_bytes()),
                'protected_scientific_inputs': A.hash_inputs()}
    if args.command == 'prepare':
        p = OUT / 'plan.json'
        if p.exists() and json.loads(p.read_text()) != manifest:
            raise RuntimeError('Experiment inputs changed; use a versioned directory instead of replacing the plan')
        save(p, manifest)
        save(OUT / 'calibration_baseline.json', json.loads((RUN / 'quality_v1/summary.json').read_text()))
    if args.command == 'run':
        if not (OUT / 'plan.json').exists() or json.loads((OUT / 'plan.json').read_text()) != manifest:
            raise RuntimeError('Prepare a fixed experiment plan first; changed scientific inputs cannot be silently mixed')
        quota()
        if args.resume_inspected_sleep:
            failure = OUT / 'claude-haiku-5-5/pmc-PMC13690664-f7/base/receipt.json'
            if not failure.exists() or not inspected_sleep_failure(json.loads(failure.read_text())):
                raise RuntimeError('Expected inspected host-sleep receipt is absent; no amendment applied')
            save(OUT / 'execution_amendment.json', {
                'reason': 'Inspected native transport failure: Mac slept during wheat response; wrapper exported two assistant turns.',
                'failed_case_preserved_not_retried': 'claude-haiku-5-5/pmc-PMC13690664-f7/base',
                'omitted_control': 'claude-haiku-5-5/arxiv-2611.04437-f2/repeat',
                'budget': 'At most 30 observed assistant turns; no additional assessment above this count.',
                'selection_limit': 'Haiku lacks one base case and its identical-repeat control. Do not claim complete validation.'})
        for model, row, variant in jobs(rows):
            if args.model and model not in args.model:
                continue
            if args.resume_inspected_sleep:
                path = OUT / model / row['row_id'] / variant / 'receipt.json'
                if path.exists() and inspected_sleep_failure(json.loads(path.read_text())):
                    print(f'Preserving inspected sleep failure, no retry: {model} {row["row_id"]}', flush=True)
                    continue
                if model == 'claude-haiku-5-5' and row['row_id'] == REVIEWED and variant == 'repeat':
                    print('Omitting Haiku repeat control to preserve assessment-attempt budget.', flush=True)
                    continue
            assess(model, row, variant)
            summarize()
        quota()
    summarize()
