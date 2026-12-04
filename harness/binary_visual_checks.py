#!/usr/bin/env python3
"""Independent binary visual-explanation labels. Does not rescore the benchmark.

14 subscription calls, one model, saved images only. The prompt never sees
Sonnet's reports. Sonnet booleans below are a frozen translation of those
saved reports, not a new Sonnet judgment and not human ground truth.
"""
import argparse
import os
import hashlib
import html
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
import compare_cheap_judges as C

ROOT = C.ROOT
RUN = C.RUN
PROMPT_VERSION = os.environ.get('BINARY_PROMPT', 'v1')
EFFORT = os.environ.get('BINARY_EFFORT', 'low')
OUT = RUN / ('binary_check_v1' if PROMPT_VERSION == 'v1' else 'binary_check_' + PROMPT_VERSION)
WRAPPER = C.WRAPPER
CHECKS = ('depiction', 'relation', 'encoding')
PROVIDER, MODEL = os.environ.get('BINARY_MODEL', 'anthropic/claude-haiku-5-5').split('/', 1)
POSITIVES = C.POSITIVES
REVIEWED = C.REVIEWED
MAX_CALLS = 14
VERSION = 'visual-binary-' + PROMPT_VERSION

# Frozen before the independent run. Quotes stay in the original Sonnet reports.
# low_confidence means the saved prose does not cleanly answer that check.
SONNET_TRANSLATION = {
    'arxiv-2609.03843-f3': {
        'depiction': False, 'relation': False, 'encoding': True, 'low_confidence': False,
        'why': 'No pictogram or scene. Arrows show topology, but the mechanism is prose. Red outlines do mark the baseline sensors.'},
    'arxiv-2611.03752-f2': {
        'depiction': True, 'relation': False, 'encoding': True, 'low_confidence': True,
        'why': 'One vector diagram shows the decomposition. The probe-to-direction pipeline is still text. The green vector is meaningful, not decoration.'},
    'arxiv-2611.04437-f2': {
        'depiction': True, 'relation': False, 'encoding': False, 'low_confidence': True,
        'why': 'The small floor-plan carries the mobility coupling. Timeout, signal strength, and selection remain prose or unlabeled box color.'},
    'arxiv-2611.05483-f1': {
        'depiction': False, 'relation': False, 'encoding': False, 'low_confidence': False,
        'why': 'Operator blocks have no wires. Pastel fills do not encode conditions or samples.'},
    'arxiv-2611.14043-f1': {
        'depiction': True, 'relation': False, 'encoding': True, 'low_confidence': True,
        'why': 'Waveform glyphs and the widening trapezoid carry some of the codec. Quantization and the STFT remain labeled boxes.'},
    'pmc-PMC13690664-f7': {
        'depiction': False, 'relation': False, 'encoding': True, 'low_confidence': False,
        'why': 'No stem, root, or anchorage is drawn. Solid, dashed, and colored arrows do carry path type.'},
    'pmc-PMC13744791-f3': {
        'depiction': False, 'relation': False, 'encoding': False, 'low_confidence': False,
        'why': 'One nucleosome icon names the topic. Transport, recruitment, and outcomes are text tiles.'},
    'pmc-PMC13752131-f1': {
        'depiction': True, 'relation': False, 'encoding': True, 'low_confidence': True,
        'why': 'The nested brain exchange is a small real depiction. Most compartments and the rest of the mechanism are labeled boxes. Clearance colors do mean something.'},
    'pmc-PMC13752564-f3': {
        'depiction': False, 'relation': False, 'encoding': True, 'low_confidence': False,
        'why': 'No membrane, virus, or vesicle is drawn. The inhibition bar and arrow glyphs encode polarity, not structure.'},
    'pmc-PMC13752573-f1': {
        'depiction': False, 'relation': False, 'encoding': False, 'low_confidence': False,
        'why': 'Circle clusters identify ligand forms. Receptors, cleavage, and signaling are colored text boxes.'},
}


def sha(value):
    return hashlib.sha256(value if isinstance(value, bytes) else value.encode()).hexdigest()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + '.tmp')
    temp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n')
    temp.replace(path)


SYSTEM_V2 = '''You judge visual explanation only. Ignore scientific correctness, polish and layout taste.
You see a reference figure and a candidate redraw. Judge the candidate. Work in this order for each check, and put what you find in the evidence field.

Mentally erase every word, number and equation from the candidate. Look at what is left.

depiction: after the text is erased, does any form still show part of what the mechanism is or where it happens? Silhouettes, scenes, cutaways, compartments, membranes, channels, waveforms, vectors or other geometry count. Realism is not required, and abstract geometry counts. A uniform box or circle that is only identified by its label is a text node and does not count, even if colored or placed in a panel. Answer false if what is left is generic boxes, pills or circles.

relation: with the text erased, does the drawing itself show what kind of interaction happens? Examples are contact or docking (binds), a path crossing a boundary or channel (passes through), an obstruction (blocks), a changing form (transforms), or a layout order such as a cycle or aligned stages. A plain arrow between boxes only says goes from A to B, so it counts as sequence and nothing more. Answer true only if at least one interaction type other than plain sequence is shown by the drawing. Answer false if the interaction types differ only in label or connector text. A bar-end or arrowhead for inhibition counts only if the figure defines it with a key or label.

encoding: list each visual variable that varies (hue, shape, line style, weight, size) and what it means. Answer false if one style carries two meanings, two styles carry one meaning, a variation has no meaning (decorative), or a meaning rests on color alone with no label, key or second cue. If nothing varies, answer true.

Set low_confidence true if a check could reasonably go either way.
Return only this JSON. In evidence, name the non-text forms you found (or say none), the interaction types the drawing shows, and each varying variable with its meaning:
{"version":"visual-binary-v2","depiction":true,"relation":false,"encoding":true,"low_confidence":false,"evidence":{"depiction":"...","relation":"...","encoding":"..."}}
'''


def system_prompt():
    if PROMPT_VERSION == 'v2':
        return SYSTEM_V2
    return (
        'Score visual explanation only. Ignore scientific correctness, polish, and whether you prefer the layout.\n'
        'A non-text graphic includes a circuit, trace, membrane, spatial scene, vector geometry, or compartment boundary. '
        'A colored rectangle with a label, or an icon that only names the topic, does not count.\n'
        'Answer three yes/no checks about the candidate image:\n'
        'depiction: a non-text graphic carries part of the mechanism.\n'
        'relation: the main causal or flow relation can be followed from arrows, line style, or spatial order without reading a paragraph.\n'
        'encoding: if color, shape, or line style varies, that variation marks a real distinction and stays consistent. '
        'If nothing varies, answer yes. Answer no only when variation is decorative or inconsistent.\n'
        'Set low_confidence true if a check could reasonably go either way.\n'
        'Return only this JSON, with one short sentence of what you see per check:\n'
        '{"version":"visual-binary-v1","depiction":true,"relation":false,"encoding":true,"low_confidence":false,'
        '"evidence":{"depiction":"...","relation":"...","encoding":"..."}}\n'
    )


def validate(report):
    if report.get('version') != VERSION:
        raise ValueError('wrong version')
    for key in CHECKS:
        if type(report.get(key)) is not bool:
            raise ValueError(key + ' must be boolean')
        text = (report.get('evidence') or {}).get(key)
        if not isinstance(text, str) or not text.strip():
            raise ValueError(key + ' evidence required')
    if type(report.get('low_confidence')) is not bool:
        raise ValueError('low_confidence must be boolean')
    return report


def images_for(row, variant):
    _, _, images = C.request(row, variant)
    return images


def prompt_for(row, variant):
    folder = RUN / 'visual_calibration' / row['row_id'] / 'base'
    mapping = json.loads((folder / 'mapping.json').read_text())
    roles = {'reference': next(label for label, kind in mapping.items() if kind == 'reference'),
             'candidate': next(label for label, kind in mapping.items() if kind == 'candidate')}
    if variant == 'swap':
        roles = {kind: 'B' if label == 'A' else 'A' for kind, label in roles.items()}
    if variant == 'positive':
        roles = {'reference': 'A', 'candidate': 'B'}
    return (f'Reference: image {roles["reference"]}. Candidate: image {roles["candidate"]}. '
            'Judge the candidate only. Return only the JSON object.')


def jobs(rows):
    for row in rows:
        yield row, 'base'
    reviewed = next(r for r in rows if r['row_id'] == REVIEWED)
    yield reviewed, 'swap'
    yield reviewed, 'repeat'
    for row in rows:
        if row['row_id'] in POSITIVES:
            yield row, 'positive'


def openai_quota():
    out = subprocess.run([sys.executable, str(ROOT / 'subscription_test/usage_snapshot.py')], capture_output=True, text=True, timeout=60)
    if out.returncode:
        raise RuntimeError('Cannot verify ChatGPT subscription quota; no model call made')
    snap = json.loads(out.stdout)
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / 'quota.jsonl').open('a') as handle:
        handle.write(json.dumps(snap) + '\n')
    window = (snap.get('rate_limit') or {}).get('primary_window') or {}
    if not (snap.get('rate_limit') or {}).get('allowed') or window.get('used_percent', 100) >= 85:
        raise RuntimeError('ChatGPT subscription unavailable or >=85% used; no call made')
    return snap


def quota():
    if PROVIDER == 'openai':
        return openai_quota()
    result = subprocess.run(['bun', str(ROOT / 'subscription_test/claude_usage_snapshot.ts')],
                            capture_output=True, text=True, timeout=110)
    if result.returncode:
        raise RuntimeError('Cannot verify Claude subscription quota; no model call made')
    snapshot = json.loads(result.stdout)
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / 'quota.jsonl').open('a') as handle:
        handle.write(json.dumps(snapshot) + '\n')
    if not any(C.account_ready(a) for a in snapshot.get('accounts', [])):
        raise RuntimeError('Claude accounts unavailable or >=85% used; no call made')
    return snapshot


def observed_turns():
    total = 0
    for path in OUT.glob(MODEL + '/*/*/receipt.json'):
        receipt = json.loads(path.read_text())
        total += max(1, len((receipt.get('usage') or {}).get('assistant_models') or []))
    return total


def assess(row, variant):
    images = images_for(row, variant)
    prefix, prompt = system_prompt(), prompt_for(row, variant)
    folder = OUT / MODEL / row['row_id'] / variant
    folder.mkdir(parents=True, exist_ok=True)
    fingerprint = sha(json.dumps({
        'model': MODEL, 'effort': EFFORT, 'system': prefix, 'prompt': prompt,
        'images': [sha(p.read_bytes()) for p in images], 'image_paths': [str(p) for p in images],
        'wrapper': sha(WRAPPER.read_bytes()),
    }, sort_keys=True))
    receipt_path = folder / 'receipt.json'
    if receipt_path.exists():
        receipt = json.loads(receipt_path.read_text())
        if receipt.get('input_sha256') != fingerprint:
            raise RuntimeError('Judge inputs changed; refusing to mix versions')
        report_path = folder / 'report.json'
        if receipt.get('status') == 'ok' and report_path.exists() and sha(report_path.read_bytes()) == receipt.get('report_sha256'):
            return 'skipped'
        raise RuntimeError('Previous attempt incomplete; inspect it before an explicit retry')
    if observed_turns() >= MAX_CALLS:
        raise RuntimeError('14-call budget exhausted; no further call made')
    quota()
    if PROVIDER == 'anthropic':
        C.verify_subscription_connection()
    (folder / 'system.txt').write_text(prefix)
    (folder / 'prompt.txt').write_text(prompt)
    receipt = {'input_sha256': fingerprint, 'status': 'started', 'model': PROVIDER + '/' + MODEL,
               'effort': EFFORT, 'variant': variant, 'row_id': row['row_id'],
               'started_at': datetime.now(timezone.utc).isoformat(), 'paid_api_charge_usd': 0}
    save(receipt_path, receipt)
    command = [sys.executable, str(WRAPPER), '--provider', PROVIDER, '--model', MODEL, '--effort', EFFORT,
               '--prompt-file', str(folder / 'prompt.txt'), '--system-prefix-file', str(folder / 'system.txt'),
               '--out', str(folder / 'reply.txt'), '--neutral-cwd', str(OUT / 'neutral_cwd'), '--timeout', '300']
    for image in images:
        command += ['--image', str(image)]
    proc = subprocess.run(command, capture_output=True, text=True, timeout=550)
    usage_path = folder / 'reply.usage.json'
    usage = json.loads(usage_path.read_text()) if usage_path.exists() else {}
    receipt.update(returncode=proc.returncode, usage=usage)
    try:
        if proc.returncode:
            raise ValueError('Subscription wrapper failed; no fallback and no retry')
        expected = PROVIDER + '/' + MODEL
        if not usage.get('assistant_models') or any(x != expected for x in usage['assistant_models']):
            raise ValueError('Answering model identity mismatch')
        raw = (folder / 'reply.txt').read_text().strip()
        if raw.startswith('```json\n') and raw.endswith('\n```'):
            raw = raw[8:-4]
        report = validate(json.loads(raw))
        save(folder / 'report.json', report)
        receipt.update(status='ok', report_sha256=sha((folder / 'report.json').read_bytes()))
    except (ValueError, KeyError, json.JSONDecodeError) as error:
        receipt.update(status='error', error=str(error))
        save(receipt_path, receipt)
        raise RuntimeError('Invalid judge result; no automatic retry') from error
    save(receipt_path, receipt)
    print(f'{row["row_id"]} {variant}: ' + ' '.join(f'{k}={report[k]}' for k in CHECKS) +
          f' low={report["low_confidence"]} output={usage.get("output_tokens")}', flush=True)
    return 'called'


def load_report(row_id, variant):
    path = OUT / MODEL / row_id / variant / 'report.json'
    return json.loads(path.read_text()) if path.exists() else None


def disagreement(row_id, report):
    translated = SONNET_TRANSLATION[row_id]
    flags = [k for k in CHECKS if report[k] != translated[k]]
    return flags, translated['low_confidence'] or report['low_confidence'] or bool(flags)


def esc(value):
    return html.escape(str(value), quote=True)


def review(rows):
    cards = []
    agreements = []
    missing = []
    for row in rows:
        report = load_report(row['row_id'], 'base')
        if report is None:
            missing.append(row['row_id'])
            continue
        flags, uncertain = disagreement(row['row_id'], report)
        item = (row, report, flags, uncertain)
        (cards if flags or uncertain else agreements).append(item)
    # A small sanity check stays visible. The rest of the agreements stay collapsed.
    sanity, rest = agreements[:2], agreements[2:]
    parts = [render_card(*item, required=True) for item in cards]
    parts += [render_card(*item, required=True, sanity=True) for item in sanity]
    if rest:
        parts.append('<details><summary>Remaining agreements, optional</summary>' +
                     ''.join(render_card(*item, required=False) for item in rest) + '</details>')
    calibration = []
    for row_id, variant in ((REVIEWED, 'swap'), (REVIEWED, 'repeat'),
                            ('pmc-PMC13752573-f1', 'positive'), ('arxiv-2611.05483-f1', 'positive')):
        report = load_report(row_id, variant)
        calibration.append(f'<li>{esc(row_id)} {esc(variant)}: {esc(bits(report) if report else "missing")}</li>')
    sonnet_swap = json.loads((RUN / 'cheap_judge_comparison/claude-sonnet-5-5' / REVIEWED / 'swap/report.json').read_text())
    sonnet_base = json.loads((RUN / 'cheap_judge_comparison/claude-sonnet-5-5' / REVIEWED / 'base/report.json').read_text())
    body = f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Binary visual checks · your adjudication</title><style>
:root{{font-family:Inter,ui-sans-serif,system-ui,sans-serif;color:#182026;background:#f4f5f6;font-size:15px;line-height:1.45}}
*{{box-sizing:border-box}}body{{margin:0}}main{{max-width:1400px;margin:auto;padding:28px 22px 80px}}
h1{{font-size:28px;letter-spacing:-.6px;margin:0 0 8px}}p{{max-width:820px}}
.warning{{background:#fff5dc;border-left:3px solid #c98a12;padding:12px 14px;margin:16px 0}}
article{{background:white;border:1px solid #dfe3e7;border-radius:12px;margin:18px 0;padding:16px 18px}}
article.required{{border-color:#e2b15a}}
.pair{{display:grid;grid-template-columns:1fr 1fr;gap:12px}}
img{{width:100%;height:auto;max-height:640px;object-fit:contain;background:#fafafa;border:1px solid #e6eaee}}
.check{{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin:8px 0}}
button{{font:inherit;border:1px solid #ccd2d8;background:white;border-radius:999px;padding:6px 12px;cursor:pointer}}
button.on{{background:#182b3d;color:white;border-color:#182b3d}}
.muted{{color:#5e6c76;font-size:13px}}
</style><main>
<h1>Which picture actually explains?</h1>
<p>These are provisional labels, not a score change. Sonnet never answered these three questions. Its yes/no values are a translation of the saved reports. Haiku answered the questions without seeing those reports. Agreement between them is not your judgment.</p>
<div class="warning">No row agrees on all three checks. Mark the gold cards. The two encoding agreements to sanity-check are wheat and ATLAS. Yes means the redraw passes that check. Unsure is allowed. Choices stay in this browser until you export.</div>
<p class="muted">Old Sonnet rubric, WiSI only: base coverage/retention {sonnet_base["coverage_level"]}/{sonnet_base["reference_retention_level"]}, reversed-order {sonnet_swap["coverage_level"]}/{sonnet_swap["reference_retention_level"]}. That reversal is already known and is not a binary-check result.</p>
<p class="muted">Missing independent labels: {esc(", ".join(missing) if missing else "none")}.</p>
{"".join(parts)}
<h2>Calibration, not part of the ten</h2>
<ul>{"".join(calibration)}</ul>
<p><button id="export" type="button">Export your labels</button> <span id="count" class="muted"></span></p>
<script>
const key='diagram-bench-binary-v1';
let labels={{}};
try{{labels=JSON.parse(localStorage.getItem(key)||'{{}}')}}catch(e){{}}
function paint(){{
  document.querySelectorAll('button[data-choice]').forEach(btn=>{{
    const id=btn.dataset.row+':'+btn.dataset.check;
    btn.classList.toggle('on', labels[id]===btn.dataset.choice);
  }});
  document.getElementById('count').textContent=Object.keys(labels).length+' choices saved in this browser';
}}
document.querySelectorAll('button[data-choice]').forEach(btn=>btn.addEventListener('click',()=>{{
  labels[btn.dataset.row+':'+btn.dataset.check]=btn.dataset.choice;
  localStorage.setItem(key, JSON.stringify(labels));
  paint();
}}));
document.getElementById('export').addEventListener('click',()=>{{
  const blob=new Blob([JSON.stringify(labels,null,2)],{{type:'application/json'}});
  const a=document.createElement('a');
  a.href=URL.createObjectURL(blob); a.download='binary-adjudication.json'; a.click();
}});
paint();
</script></main>'''
    path = OUT / 'review.html'
    path.write_text(body)
    return path, len(cards), len(agreements), missing


def bits(report):
    return '/'.join(('Y' if report[k] else 'N') for k in CHECKS) + (' ?' if report['low_confidence'] else '')


def render_card(row, report, flags, uncertain, required, sanity=False):
    fid = row['row_id']
    translated = SONNET_TRANSLATION[fid]
    sonnet = json.loads((RUN / 'cheap_judge_comparison/claude-sonnet-5-5' / fid / 'base/report.json').read_text())
    ref = f'../rows/{fid}/reference.png'
    cand = f'../candidates/{fid}/gpt-6.1-sol/s1.png'
    checks = []
    for key in CHECKS:
        mark = 'differs' if key in flags else 'same'
        checks.append(
            f'<div class="check"><strong>{key}</strong> '
            f'<span class="muted">Sonnet translation {yesno(translated[key])} · Haiku {yesno(report[key])} · {mark}</span>'
            + ''.join(f'<button type="button" data-choice="{choice}" data-row="{esc(fid)}" data-check="{key}">{choice}</button>'
                      for choice in ('yes', 'no', 'unsure'))
            + f'<span class="muted">{esc(report["evidence"][key])}</span></div>')
    tag = 'Please also check this agreement.' if sanity else ('Needs your call.' if required else 'Agreement.')
    if fid in ('pmc-PMC13690664-f7', 'arxiv-2609.03843-f3'):
        tag += ' Sanity-check the encoding yes/yes.'
    klass = 'required' if required else ''
    evidence = ''.join(f'<li>{esc(x)}</li>' for x in sonnet['visible_evidence'] + sonnet['missing_visual_explanation'])
    return f'''<article class="{klass}" id="{esc(fid)}"><p class="muted">{esc(tag)} {esc(row["title"])}</p>
<div class="pair"><div><div class="muted">Published reference</div><img src="{ref}" alt="Published reference"></div>
<div><div class="muted">Redraw</div><img src="{cand}" alt="Redraw"></div></div>
{''.join(checks)}
<details><summary>Sonnet's original words</summary><ul>{evidence}</ul>
<p class="muted">{esc(translated["why"])}</p></details></article>'''


def yesno(value):
    return 'yes' if value else 'no'


def budget_record():
    return {
        'paid_api_charge_usd': 0,
        'calls': MAX_CALLS,
        'model': PROVIDER + '/' + MODEL + '#' + EFFORT,
        'openai': 'not used; weekly limit already reached',
        'stop_if_claude_weekly_utilization_at_least': 85,
        'does_not_change_scores': True,
        'recorded_at': datetime.now(timezone.utc).isoformat(),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=('budget', 'run', 'review'))
    args = parser.parse_args()
    rows = json.loads((RUN / 'index.json').read_text())['rows']
    if len(list(jobs(rows))) != MAX_CALLS:
        raise SystemExit('call plan drifted')
    OUT.mkdir(parents=True, exist_ok=True)
    save(OUT / 'sonnet_translation.json', {
        'method': 'Frozen translation of saved Sonnet base reports. Not a new Sonnet call and not human ground truth.',
        'rows': SONNET_TRANSLATION,
    })
    save(OUT / ('budget.json' if MODEL == 'claude-haiku-5-5' else f'budget_{MODEL}.json'), budget_record())
    if args.command == 'budget':
        print(json.dumps(budget_record(), indent=2))
        return
    if args.command == 'run':
        for row, variant in jobs(rows):
            assess(row, variant)
    if MODEL != 'claude-haiku-5-5':
        print('run complete; compare with moritz_adjudication.json')
        return
    path, disputed, agreed, missing = review(rows)
    print(f'review {path} disputed_or_uncertain={disputed} agreements={agreed} missing={len(missing)}')


if __name__ == '__main__':
    main()
