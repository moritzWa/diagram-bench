#!/usr/bin/env python3
"""One-call probe of the v3 criteria on 10 published figures from the frozen 422.

Not a rescore. These are sources, not redraws, so faithfulness is not applicable.
Subscription only. Does not write benchmark scores.
"""
import hashlib
import html
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'runs/criteria_v3_probe'
WRAPPER = ROOT / 'subscription_test/run_opencode_model.py'
FROZEN = ROOT / 'browser/frozen_selection.json'
VERSION = 'criteria-v3'
PROVIDER, MODEL = 'openai', 'gpt-6-astra'
EFFORT = 'medium'
LEVELS = ('no', 'partly', 'yes', 'na')
CHECKS = ('encoding', 'connectors', 'labels', 'hierarchy', 'layout', 'quiet', 'status', 'mechanism')
# Diverse, outside the ten-row pilot. Mix of drawn mechanisms, box workflows, and schematics.
IDS = (
    'pmc-PMC13670170-f6',
    'pmc-PMC13646457-f1',
    'pmc-PMC13640297-f1',
    'pmc-PMC13662648-f4',
    'pmc-PMC13687032-f3',
    'pmc-PMC13666715-f8',
    'azure-arch-baseline_azure_machine_learning_inference_content_prod_machine_learning_architecture-f1',
    'arxiv-2607.03601-f2',
    'arxiv-2611.11935-f1',
    'arxiv-2611.02652-f1',
)


def sha(value):
    return hashlib.sha256(value if isinstance(value, bytes) else value.encode()).hexdigest()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + '.tmp')
    temp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n')
    temp.replace(path)


def figures():
    by_id = {f['id']: f for f in json.loads(FROZEN.read_text())['figures']}
    return [by_id[i] for i in IDS]


def system_prompt():
    return (
        'Score one published diagram. Labeled boxes and labeled arrows are normal and often the right tool. '
        'Do not prefer pictures over boxes. Do not count shapes or colors. Do not judge scientific correctness beyond what the caption states.\n'
        'Answer each check no, partly, or yes. partly means it holds for some of the figure and fails for a substantial part. '
        'It is not a hedge. Use na only where the check says so.\n'
        'encoding: where color, shape, size or line style differs, the difference matches a real distinction, and the same thing keeps the same look. Uniform styling is yes.\n'
        'connectors: a reader can tell what each kind of line or arrow means, from context, a label or a key. Different relationships that matter are not drawn as one identical unmarked connector.\n'
        'labels: text is readable at this size and sits next to what it names. A code that must be looked up elsewhere is no.\n'
        'hierarchy: a viewer can tell where to start and what the main point is. Primary content is more prominent than supporting content. Equal items look equal.\n'
        'layout: related items are grouped, flow follows one direction or a ring if the process repeats, and compared panels share layout and scale.\n'
        'quiet: frames, grids and decoration stay quieter than the content. yes if nothing shouts over the content.\n'
        'status: if the caption marks a claim as proposed, putative or uncertain, that distinction is drawn (dashed, faded, or a symbol). na if the caption marks nothing as uncertain.\n'
        'mechanism: spatial or physical facts (where something is, what contains what, a drawn structure) are shown by the drawing, not only by a label. na if the content is a workflow, pipeline or abstract process with no physical place.\n'
        'Return only this JSON, one short sentence of what you see per check:\n'
        '{"version":"criteria-v3","encoding":{"level":"yes","evidence":"..."},"connectors":{"level":"yes","evidence":"..."},'
        '"labels":{"level":"yes","evidence":"..."},"hierarchy":{"level":"yes","evidence":"..."},'
        '"layout":{"level":"yes","evidence":"..."},"quiet":{"level":"yes","evidence":"..."},'
        '"status":{"level":"na","evidence":"..."},"mechanism":{"level":"na","evidence":"..."}}\n'
    )


def validate(report):
    if report.get('version') != VERSION:
        raise ValueError('wrong version')
    for key in CHECKS:
        item = report.get(key) or {}
        if item.get('level') not in LEVELS:
            raise ValueError(key + ' level')
        if not isinstance(item.get('evidence'), str) or not item['evidence'].strip():
            raise ValueError(key + ' evidence')
    return report


def quota():
    proc = subprocess.run([sys.executable, str(ROOT / 'subscription_test/usage_snapshot.py')],
                          capture_output=True, text=True, timeout=60)
    if proc.returncode:
        raise RuntimeError('Cannot verify ChatGPT quota; no call made')
    snap = json.loads(proc.stdout)
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / 'quota.jsonl').open('a') as handle:
        handle.write(json.dumps({'at': datetime.now(timezone.utc).isoformat(), 'used': (snap.get('rate_limit') or {}).get('primary_window')}) + '\n')
    window = (snap.get('rate_limit') or {}).get('primary_window') or {}
    if not (snap.get('rate_limit') or {}).get('allowed') or window.get('used_percent', 100) >= 85:
        raise RuntimeError('ChatGPT subscription unavailable or >=85% used; no call made')


def assess(fig):
    src = ROOT / 'browser' / fig['image']
    folder = OUT / MODEL / fig['id']
    folder.mkdir(parents=True, exist_ok=True)
    image = folder / 'figure.jpg'
    if not image.exists() or image.read_bytes() != src.read_bytes():
        image.write_bytes(src.read_bytes())
    prompt = 'CAPTION:\n' + fig.get('caption', '')[:1800] + '\nReturn only the JSON object.'
    prefix = system_prompt()
    fingerprint = sha(json.dumps({'model': MODEL, 'effort': EFFORT, 'system': prefix, 'prompt': prompt,
                                  'image': sha(image.read_bytes())}, sort_keys=True))
    receipt_path = folder / 'receipt.json'
    if receipt_path.exists():
        receipt = json.loads(receipt_path.read_text())
        report_path = folder / 'report.json'
        if receipt.get('input_sha256') == fingerprint and receipt.get('status') == 'ok' and report_path.exists():
            return 'skipped'
        if receipt.get('status') == 'error':
            raise RuntimeError('Previous attempt failed; inspect ' + str(receipt_path))
    quota()
    (folder / 'system.txt').write_text(prefix)
    (folder / 'prompt.txt').write_text(prompt)
    save(receipt_path, {'input_sha256': fingerprint, 'status': 'started', 'model': PROVIDER + '/' + MODEL,
                        'effort': EFFORT, 'paid_api_charge_usd': 0, 'id': fig['id'],
                        'started_at': datetime.now(timezone.utc).isoformat()})
    proc = subprocess.run([sys.executable, str(WRAPPER), '--provider', PROVIDER, '--model', MODEL, '--effort', EFFORT,
                           '--prompt-file', str(folder / 'prompt.txt'), '--system-prefix-file', str(folder / 'system.txt'),
                           '--image', str(image), '--out', str(folder / 'reply.txt'),
                           '--neutral-cwd', str(OUT / 'neutral_cwd'), '--timeout', '400'],
                          capture_output=True, text=True, timeout=700)
    usage_path = folder / 'reply.usage.json'
    usage = json.loads(usage_path.read_text()) if usage_path.exists() else {}
    receipt = json.loads(receipt_path.read_text())
    receipt.update(returncode=proc.returncode, usage=usage)
    try:
        if proc.returncode:
            raise ValueError('wrapper failed: ' + (usage.get('error') or '')[:240])
        expected = PROVIDER + '/' + MODEL
        if not usage.get('assistant_models') or any(x != expected for x in usage['assistant_models']):
            raise ValueError('model mismatch ' + str(usage.get('assistant_models')))
        raw = (folder / 'reply.txt').read_text().strip()
        if raw.startswith('```'):
            raw = raw.split('\n', 1)[1].rsplit('```', 1)[0]
        report = validate(json.loads(raw))
        save(folder / 'report.json', report)
        receipt.update(status='ok', report_sha256=sha((folder / 'report.json').read_bytes()))
    except (ValueError, KeyError, json.JSONDecodeError) as error:
        receipt.update(status='error', error=str(error))
        save(receipt_path, receipt)
        raise RuntimeError('Invalid judge result; no automatic retry') from error
    save(receipt_path, receipt)
    bits = ' '.join(f'{k}={report[k]["level"]}' for k in CHECKS)
    print(fig['id'], bits, 'out', usage.get('output_tokens'), flush=True)
    return 'called'


def esc(value):
    return html.escape(str(value), quote=True)


def review():
    cards = []
    for fig in figures():
        path = OUT / MODEL / fig['id'] / 'report.json'
        if not path.exists():
            cards.append(f'<article><h2>{esc(fig["id"])}</h2><p>missing</p></article>')
            continue
        report = json.loads(path.read_text())
        rows = []
        for key in CHECKS:
            item = report[key]
            fid = esc(fig['id'])
            buttons = ''.join(
                f'<button type="button" data-choice="{choice}" data-row="{fid}" data-check="{key}">{choice}</button>'
                for choice in ('agree', 'disagree', 'unsure'))
            rows.append(
                f'<tr><td>{key}</td><td class="lv {esc(item["level"])}">{esc(item["level"])}</td>'
                f'<td>{esc(item["evidence"])}</td><td>{buttons}</td></tr>')
        rel = f'gpt-6-astra/{fig["id"]}/figure.jpg'
        cards.append(
            f'<article id="{esc(fig["id"])}"><p class="muted">{esc(fig["field"])}</p><h2>{esc(fig["title"][:140])}</h2>'
            f'<img src="{rel}" alt=""><p class="cap">{esc(fig.get("caption", "")[:500])}</p>'
            f'<table><tr><th>Check</th><th>Judge</th><th>What it said it saw</th><th>You</th></tr>{"".join(rows)}</table></article>')
    body = f'''<!doctype html><html lang="en"><meta charset="utf-8"><title>Criteria v3 probe</title>
<style>
:root{{font-family:Inter,ui-sans-serif,system-ui,sans-serif;color:#1c2630;background:#f4f5f6;font-size:15px;line-height:1.4}}
body{{margin:0}}main{{max-width:1100px;margin:auto;padding:24px 18px 80px}}
h1{{font-size:26px;margin:0 0 6px}}article{{background:#fff;border:1px solid #e2b15a;border-radius:12px;padding:14px 16px;margin:16px 0}}
img{{width:100%;max-height:720px;object-fit:contain;background:#fafafa;border:1px solid #e6eaee}}
table{{width:100%;border-collapse:collapse;margin-top:8px}}td,th{{border-top:1px solid #e6eaee;padding:6px 8px;text-align:left;vertical-align:top}}
.lv{{font-weight:700;width:70px}}.yes{{color:#1d7a32}}.no{{color:#a12622}}.partly{{color:#8a5a0a}}.na{{color:#667}}
button{{font:inherit;border:1px solid #ccd2d8;background:#fff;border-radius:999px;padding:4px 10px;cursor:pointer;margin-right:4px}}
button.on{{background:#182b3d;color:#fff;border-color:#182b3d}}
.cap,.muted{{color:#5e6c76;font-size:13px}}
</style><main>
<h1>Does the judge read these nine checks correctly?</h1>
<p>Ten published figures, not redraws. Faithfulness is not in this test, because there is no redraw to compare. Agree means the judge's no / partly / yes matches what you see. Choices stay in this browser.</p>
{"".join(cards)}
<p><button id="export" type="button">Export your marks</button> <span id="count" class="muted"></span></p>
<script>
const key='diagram-bench-criteria-v3';
let labels={{}};
try{{labels=JSON.parse(localStorage.getItem(key)||'{{}}')}}catch(e){{}}
function paint(){{
  document.querySelectorAll('button[data-choice]').forEach(b=>{{
    b.classList.toggle('on', labels[b.dataset.row+':'+b.dataset.check]===b.dataset.choice);
  }});
  document.getElementById('count').textContent=Object.keys(labels).length+' marks saved';
}}
document.querySelectorAll('button[data-choice]').forEach(b=>b.addEventListener('click',()=>{{
  labels[b.dataset.row+':'+b.dataset.check]=b.dataset.choice;
  localStorage.setItem(key, JSON.stringify(labels)); paint();
}}));
document.getElementById('export').addEventListener('click',()=>{{
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob([JSON.stringify(labels,null,2)],{{type:'application/json'}}));
  a.download='criteria-v3-review.json'; a.click();
}});
paint();
</script></main>'''
    path = OUT / 'review.html'
    path.write_text(body)
    return path


def main():
    command = sys.argv[1] if len(sys.argv) > 1 else 'run'
    if command == 'run':
        for fig in figures():
            assess(fig)
    path = review()
    print('review', path)


if __name__ == '__main__':
    main()
