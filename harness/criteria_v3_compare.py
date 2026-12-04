#!/usr/bin/env python3
"""Redraw 10 published figures from their captions, score both sides, then ask a second model
whether the scores are fair. Does not change benchmark scores. Subscription only.

na is not a allowed answer. Every check is no, partly, or yes.
"""
import hashlib
import html
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'runs/criteria_v3_compare'
WRAPPER = ROOT / 'subscription_test/run_opencode_model.py'
FROZEN = ROOT / 'browser/frozen_selection.json'
PROBE = ROOT / 'harness/criteria_v3_probe.py'
DRAWER = 'gpt-6.1-sol'
JUDGE = 'gpt-6-astra'
CHECKS = ('encoding', 'connectors', 'labels', 'hierarchy', 'layout', 'quiet', 'status', 'mechanism')
LEVELS = ('no', 'partly', 'yes')


def ids():
    text = PROBE.read_text().split('IDS = (', 1)[1].split(')', 1)[0]
    return [line.split("'")[1] for line in text.splitlines() if "'" in line]


def figures():
    by_id = {f['id']: f for f in json.loads(FROZEN.read_text())['figures']}
    return [by_id[i] for i in ids()]


def sha(value):
    return hashlib.sha256(value if isinstance(value, bytes) else value.encode()).hexdigest()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + '.tmp')
    temp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n')
    temp.replace(path)


def quota():
    proc = subprocess.run([sys.executable, str(ROOT / 'subscription_test/usage_snapshot.py')],
                          capture_output=True, text=True, timeout=60)
    if proc.returncode:
        raise RuntimeError('Cannot verify ChatGPT quota; no call made')
    snap = json.loads(proc.stdout)
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / 'quota.jsonl').open('a') as handle:
        handle.write(json.dumps({'at': datetime.now(timezone.utc).isoformat(),
                                 'used': (snap.get('rate_limit') or {}).get('primary_window')}) + '\n')
    window = (snap.get('rate_limit') or {}).get('primary_window') or {}
    if not (snap.get('rate_limit') or {}).get('allowed') or window.get('used_percent', 100) >= 85:
        raise RuntimeError('ChatGPT subscription unavailable or >=85% used; stopped')


def call(folder, model, effort, prompt, system, images, timeout=700):
    folder.mkdir(parents=True, exist_ok=True)
    fingerprint = sha(json.dumps({
        'model': model, 'effort': effort, 'system': system, 'prompt': prompt,
        'images': [sha(Path(p).read_bytes()) for p in images],
    }, sort_keys=True))
    receipt_path = folder / 'receipt.json'
    reply = folder / 'reply.txt'
    if receipt_path.exists():
        receipt = json.loads(receipt_path.read_text())
        if receipt.get('input_sha256') == fingerprint and receipt.get('status') == 'ok' and reply.exists():
            return reply.read_text(), 'skipped'
        if receipt.get('status') == 'error' and receipt.get('input_sha256') == fingerprint:
            raise RuntimeError('Previous attempt failed; inspect ' + str(receipt_path))
    quota()
    (folder / 'system.txt').write_text(system)
    (folder / 'prompt.txt').write_text(prompt)
    save(receipt_path, {'input_sha256': fingerprint, 'status': 'started', 'model': 'openai/' + model,
                        'effort': effort, 'paid_api_charge_usd': 0,
                        'started_at': datetime.now(timezone.utc).isoformat()})
    command = [sys.executable, str(WRAPPER), '--provider', 'openai', '--model', model, '--effort', effort,
               '--prompt-file', str(folder / 'prompt.txt'), '--system-prefix-file', str(folder / 'system.txt'),
               '--out', str(reply), '--neutral-cwd', str(OUT / 'neutral_cwd'), '--timeout', str(timeout)]
    for image in images:
        command += ['--image', str(image)]
    proc = subprocess.run(command, capture_output=True, text=True, timeout=timeout + 120)
    usage_path = folder / 'reply.usage.json'
    usage = json.loads(usage_path.read_text()) if usage_path.exists() else {}
    receipt = json.loads(receipt_path.read_text())
    receipt.update(returncode=proc.returncode, usage=usage)
    if proc.returncode or not reply.exists() or not reply.read_text().strip():
        receipt.update(status='error', error=(usage.get('error') or proc.stderr or 'empty')[:400])
        save(receipt_path, receipt)
        raise RuntimeError(folder.name + ' call failed')
    models = usage.get('assistant_models') or []
    if models and any(x != 'openai/' + model for x in models):
        receipt.update(status='error', error='model mismatch ' + str(models))
        save(receipt_path, receipt)
        raise RuntimeError('model mismatch')
    receipt['status'] = 'ok'
    save(receipt_path, receipt)
    return reply.read_text(), 'called'


def extract_svg(text):
    start, end = text.find('<svg'), text.rfind('</svg>')
    if start < 0 or end < 0:
        return None
    return text[start:end + 6]


def draw_prompt(fig):
    return (
        'Draw one scientific or technical figure as SVG.\n'
        'The caption is the only source. Show what it says this figure shows. '
        'Do not add components, numbers or claims from general knowledge. Layout is your decision.\n'
        'Reply with one SVG and nothing else. It starts with <svg and ends with </svg>.\n'
        'Root element: <svg xmlns="http://www.w3.org/2000/svg" width="1600" height="1200" viewBox="0 0 1600 1200">.\n'
        'No image, script, foreignObject, external file, font or link. Text is real <text>, never paths. '
        'Fonts: sans-serif, serif, monospace. No text smaller than 16px.\n\n'
        'CAPTION:\n' + fig.get('caption', '')[:1800]
    )


def judge_system():
    return (
        'Score one diagram. Labeled boxes and labeled arrows are normal and often the right tool. '
        'Do not prefer pictures over boxes. Do not count shapes or colors.\n'
        'Every check is no, partly, or yes. partly means it holds for some of the figure and fails for a substantial part. '
        'There is no na.\n'
        'encoding: where color, shape, size or line style differs, the difference matches a real distinction, and the same thing keeps the same look. Uniform styling is yes.\n'
        'connectors: a reader can tell what each kind of line or arrow means. Different relationships that matter are not drawn as one identical unmarked connector.\n'
        'labels: text is readable and sits next to what it names. A lookup code is no.\n'
        'hierarchy: a viewer can tell where to start and what the main point is. Equal items look equal.\n'
        'layout: related items are grouped, flow has one direction or a ring if the process repeats, and compared panels share layout and scale.\n'
        'quiet: frames, grids and decoration stay quieter than the content.\n'
        'status: if the caption marks a claim as proposed or uncertain, the figure shows that (dashed, faded, or a symbol). '
        'If the caption marks nothing as uncertain and the figure does not invent uncertainty, yes.\n'
        'mechanism: if the content has a physical place or structure, the drawing shows it, not only a label. '
        'If the content is a workflow or abstract process, yes when boxes and arrows carry it without pretending to be a physical scene.\n'
        'Return only JSON, one short sentence per check:\n'
        '{"version":"criteria-v3b",' + ','.join(f'"{k}":{{"level":"yes","evidence":"..."}}' for k in CHECKS) + '}\n'
    )


def validate_scores(report):
    if report.get('version') != 'criteria-v3b':
        raise ValueError('version')
    for key in CHECKS:
        item = report.get(key) or {}
        if item.get('level') not in LEVELS or not str(item.get('evidence', '')).strip():
            raise ValueError(key)
    return report


def json_from(text):
    raw = text.strip()
    if raw.startswith('```'):
        raw = raw.split('\n', 1)[1].rsplit('```', 1)[0]
    start, end = raw.find('{'), raw.rfind('}')
    return json.loads(raw[start:end + 1])


def score(fig, role, image):
    folder = OUT / role / fig['id']
    text, how = call(folder, JUDGE, 'medium',
                     'CAPTION:\n' + fig.get('caption', '')[:1800] + '\nReturn only the JSON object.',
                     judge_system(), [image], timeout=400)
    if how == 'skipped' and (folder / 'report.json').exists():
        return 'skipped'
    report = validate_scores(json_from(text))
    save(folder / 'report.json', report)
    print(role, fig['id'], ' '.join(f'{k}={report[k]["level"]}' for k in CHECKS), flush=True)
    return 'called'


def meta(fig, original, generated):
    folder = OUT / 'meta' / fig['id']
    orig = json.loads((OUT / 'original' / fig['id'] / 'report.json').read_text())
    gen = json.loads((OUT / 'generated' / fig['id'] / 'report.json').read_text())
    prompt = (
        'Image A is the published figure. Image B is a redraw made from the caption only, not from the full paper.\n'
        'A judge scored each image on the same checks. For each check, say whether that score is fair for that image. '
        'Then say if the check wording should change, in one sentence, or "none".\n'
        'Do not reward pictures over boxes. Return only JSON:\n'
        '{"checks":{' + ','.join(f'"{k}":{{"original_fair":true,"generated_fair":true,"change":"none"}}' for k in CHECKS) + '}}\n\n'
        'ORIGINAL SCORES:\n' + json.dumps(orig) + '\nGENERATED SCORES:\n' + json.dumps(gen)
    )
    system = 'Review the scores. Be specific. A fair score can still be yes on a boxes-and-arrows figure.'
    text, how = call(folder, DRAWER, 'low', prompt, system, [original, generated], timeout=400)
    if how == 'skipped' and (folder / 'report.json').exists():
        return 'skipped'
    report = json_from(text)
    save(folder / 'report.json', report)
    print('meta', fig['id'], flush=True)
    return 'called'


def render(svg_path, png_path):
    if png_path.exists() and png_path.stat().st_mtime >= svg_path.stat().st_mtime:
        return
    html_path = svg_path.with_suffix('.html')
    html_path.write_text(
        '<!doctype html><meta charset="utf-8"><style>body{margin:0;background:#fff}</style>'
        f'<img src="{svg_path.name}" width="1600" height="1200">')
    chrome = sorted(Path.home().glob('Library/Caches/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell'))[-1]
    subprocess.run([str(chrome), '--headless', '--disable-gpu', '--hide-scrollbars',
                    f'--screenshot={png_path}', '--window-size=1600,1200', html_path.as_uri()],
                   check=True, timeout=60, capture_output=True)


def generate(fig):
    folder = OUT / 'draw' / fig['id']
    svg_path = folder / 'redraw.svg'
    if svg_path.exists() and '<svg' in svg_path.read_text()[:200]:
        return 'skipped'
    text, _ = call(folder, DRAWER, 'low', draw_prompt(fig), 'Draw the figure. Reply with SVG only.', [], timeout=500)
    svg = extract_svg(text)
    if not svg:
        raise RuntimeError('no svg in ' + fig['id'])
    svg_path.write_text(svg)
    print('drew', fig['id'], len(svg), flush=True)
    return 'called'


def esc(value):
    return html.escape(str(value), quote=True)


def score_table(report):
    rows = []
    for key in CHECKS:
        item = report[key]
        rows.append(f'<tr><td>{key}</td><td class="lv {item["level"]}">{item["level"]}</td><td>{esc(item["evidence"])}</td></tr>')
    return '<table>' + ''.join(rows) + '</table>'


def review():
    cards = []
    for fig in figures():
        gen_png = OUT / 'draw' / fig['id'] / 'redraw.png'
        orig_rel = Path('../../browser') / fig['image']
        gen_report = OUT / 'generated' / fig['id'] / 'report.json'
        orig_report = OUT / 'original' / fig['id'] / 'report.json'
        meta_path = OUT / 'meta' / fig['id'] / 'report.json'
        notes = ''
        if meta_path.exists():
            data = json.loads(meta_path.read_text()).get('checks', {})
            bits = []
            for key in CHECKS:
                item = data.get(key) or {}
                change = item.get('change') or 'none'
                if item.get('original_fair') is False or item.get('generated_fair') is False or change not in ('none', ''):
                    bits.append(f'<li><b>{key}</b> original {item.get("original_fair")} / redraw {item.get("generated_fair")}: {esc(change)}</li>')
            notes = '<ul>' + ''.join(bits) + '</ul>' if bits else '<p class="muted">Second model: no check to change.</p>'
        cards.append(f'''<article>
<h2>{esc(fig["title"][:120])}</h2>
<p class="muted">{esc(fig["field"])}</p>
<div class="pair">
<div><h3>Published</h3><img src="{orig_rel}" alt="">
{score_table(json.loads(orig_report.read_text())) if orig_report.exists() else "<p>not scored</p>"}</div>
<div><h3>Redraw from caption</h3>{f'<img src="draw/{fig["id"]}/redraw.png" alt="">' if gen_png.exists() else "<p>no redraw</p>"}
{score_table(json.loads(gen_report.read_text())) if gen_report.exists() else "<p>not scored</p>"}</div>
</div>
<h3>Second model on the scores</h3>{notes}
</article>''')
    page = OUT / 'compare.html'
    page.write_text(f'''<!doctype html><meta charset="utf-8"><title>Original and redraw</title>
<style>
body{{margin:0;font:15px/1.4 Inter,ui-sans-serif,system-ui;color:#1c2630;background:#f4f5f6}}
main{{max-width:1400px;margin:auto;padding:24px 18px 80px}}
article{{background:#fff;border:1px solid #dde2e6;border-radius:12px;padding:14px 16px;margin:16px 0}}
.pair{{display:grid;grid-template-columns:1fr 1fr;gap:16px}}
img{{width:100%;max-height:640px;object-fit:contain;background:#fafafa;border:1px solid #e6eaee}}
table{{width:100%;border-collapse:collapse}}td{{border-top:1px solid #eee;padding:4px 6px;vertical-align:top}}
.lv{{font-weight:700;width:64px}}.yes{{color:#1d7a32}}.no{{color:#a12622}}.partly{{color:#8a5a0a}}
.muted{{color:#5e6c76;font-size:13px}}h1{{font-size:26px}}
@media(max-width:800px){{.pair{{grid-template-columns:1fr}}}}
</style><main>
<h1>Published figure and a caption-only redraw</h1>
<p>Scores are no / partly / yes. There is no "not applicable". The redraw saw the caption only, not the paper, so a thinner drawing is expected. The notes are a second model's opinion of the scores, not a new score. Nothing here changes the benchmark.</p>
{''.join(cards)}</main>''')
    return page


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for fig in figures():
        try:
            generate(fig)
            render(OUT / 'draw' / fig['id'] / 'redraw.svg', OUT / 'draw' / fig['id'] / 'redraw.png')
        except (RuntimeError, subprocess.CalledProcessError, OSError) as error:
            print('DRAW FAIL', fig['id'], error, flush=True)
    for fig in figures():
        src = ROOT / 'browser' / fig['image']
        try:
            score(fig, 'original', src)
        except RuntimeError as error:
            print('SCORE FAIL original', fig['id'], error, flush=True)
        png = OUT / 'draw' / fig['id'] / 'redraw.png'
        if png.exists():
            try:
                score(fig, 'generated', png)
                meta(fig, src, png)
            except RuntimeError as error:
                print('SCORE FAIL generated', fig['id'], error, flush=True)
    print('review', review())


if __name__ == '__main__':
    main()
