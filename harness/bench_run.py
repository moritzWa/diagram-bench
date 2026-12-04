#!/usr/bin/env python3
"""Benchmark generation, one drawing per row per model. Subscription only, no paid API. No scoring here.

usage: bench_run.py --provider openai --model gpt-6.2-sol [--effort low] [--workers 4] [--limit N] [--out-name bench_v1]

Prompt per row: prompts/generation_task.md (Track A message, unchanged) with the frozen hint list inserted before
OUTPUT FORMAT (prompts/bench_hint_block.md; rows with an empty list get no block). Canvas 1600 x round(1600 * h / w).
Resumable: a row with a valid redraw.svg is skipped. Stops the whole run on a usage-limit exit or when quota is >= 85%.
Only the final reply is kept; a failed row is recorded in its receipt and not retried within a run (transport errors once).
"""
import argparse
import hashlib
import json
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HINTS = ROOT / 'runs/hints_v5'
WRAPPER = ROOT / 'subscription_test/run_opencode_model.py'
TRANSPORT = ('provider.transport', 'ECONNRESET', 'WebSocket closed', 'Network is unreachable', 'nodename nor servname')
STOP = threading.Event()
LOCK = threading.Lock()
CLAUDE_CHECK = [0.0]


def sha(value):
    return hashlib.sha256(value if isinstance(value, bytes) else value.encode()).hexdigest()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + '.tmp')
    temp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n')
    temp.replace(path)


def task_template():
    text = (ROOT / 'prompts/generation_task.md').read_text()
    block = text.split('## Track A (blind, single shot): user message', 1)[1].split('```text', 1)[1].split('```', 1)[0]
    return block.strip('\n')


def build_prompt(row, fig, hints):
    brief = Path(row['brief']).read_text().strip()
    height = round(1600 * fig['height'] / fig['width'])
    prompt = (task_template().replace('{{BRIEF}}', brief).replace('{{CANVAS_W}}', '1600').replace('{{CANVAS_H}}', str(height))
              .replace('{{FLOOR_PX}}', '16').replace('{{SUB_FLOOR_PX}}', '11'))
    points = hints.get(row['id'], [])
    if points:
        marker = 'OUTPUT FORMAT (hard requirements)'
        head, tail = prompt.split(marker, 1)
        block = (ROOT / 'prompts/bench_hint_block.md').read_text().format(items='\n'.join(f'- {p}' for p in points))
        prompt = head + block + '\n' + marker + tail
    return prompt, height


def quota(provider, cap=85):
    if provider == 'openai':
        for attempt in range(4):
            proc = subprocess.run([sys.executable, str(ROOT / 'subscription_test/usage_snapshot.py')], capture_output=True, text=True, timeout=60)
            if not proc.returncode:
                break
            time.sleep(20 * (attempt + 1))
        if proc.returncode:
            raise RuntimeError('cannot verify ChatGPT quota')
        limits = json.loads(proc.stdout).get('rate_limit') or {}
        windows = [w for w in (limits.get('primary_window'), limits.get('secondary_window')) if w]
        if not limits.get('allowed') or limits.get('limit_reached') or any(w.get('used_percent', 100) >= cap for w in windows):
            raise RuntimeError('ChatGPT subscription unavailable or >= 85% used')
        return windows[0].get('used_percent') if windows else None
    with LOCK:
        if time.time() - CLAUDE_CHECK[0] < 300:
            return None
        proc = None
        for attempt in range(12):
            proc = subprocess.run(['bun', str(ROOT / 'subscription_test/claude_usage_snapshot.ts')], capture_output=True, text=True, timeout=110)
            accounts = json.loads(proc.stdout).get('accounts', []) if proc.returncode == 0 else []
            if accounts and any(a.get('status') == 200 and isinstance(a.get('seven_day'), dict) for a in accounts):
                break
            time.sleep(90)
        if proc.returncode or not any(a.get('status') == 200 and isinstance(a.get('seven_day'), dict) for a in accounts):
            raise RuntimeError('cannot verify Claude quota')
        with (ROOT / 'runs' / 'claude_quota_log.jsonl').open('a') as handle:
            handle.write(json.dumps({'at': time.time(), 'accounts': [{'a': a.get('account', '')[:14], 'seven_day': (a.get('seven_day') or {}).get('utilization')} for a in accounts]}) + '\n')
    ready = []
    for account in accounts:
        windows = [account.get(k) for k in ('seven_day', 'five_hour', 'seven_day_sonnet')]
        ok = account.get('status') == 200 and isinstance(account.get('seven_day'), dict) and \
            all(w is None or (isinstance(w, dict) and w.get('utilization', 100) < cap) for w in windows)
        ready.append(ok)
    if not any(ready):
        raise RuntimeError('Claude accounts unavailable or >= 85% used')
    CLAUDE_CHECK[0] = time.time()
    return None


def extract_svg(text):
    start, end = text.find('<svg'), text.rfind('</svg>')
    return text[start:end + 6] if start >= 0 and end >= 0 else None


def render(svg_path, png_path, height):
    html_path = svg_path.with_suffix('.html')
    html_path.write_text('<!doctype html><meta charset="utf-8"><style>body{margin:0;background:#fff}</style>'
                         f'<img src="{svg_path.name}" width="1600" height="{height}">')
    chrome = sorted(Path.home().glob('Library/Caches/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell'))[-1]
    subprocess.run([str(chrome), '--headless', '--disable-gpu', '--hide-scrollbars', f'--screenshot={png_path}',
                    f'--window-size=1600,{height}', html_path.as_uri()], check=True, timeout=90, capture_output=True)


def one(args, row, fig, hints, base, worker):
    if STOP.is_set():
        return 'stopped'
    folder = base / row['id']
    svg_path = folder / 'redraw.svg'
    if svg_path.exists() and '<svg' in svg_path.read_text()[:300]:
        return 'skipped'
    prior = folder / 'receipt.json'
    if prior.exists():
        previous = json.loads(prior.read_text())
        if 'provider.content-filter' in previous.get('error', ''):
            return 'refused'
        archive = folder / ('receipt_previous_' + str(time.time_ns()) + '.json')
        archive.write_text(prior.read_text())
    prompt, height = build_prompt(row, fig, hints)
    fingerprint = sha(json.dumps({'model': args.model, 'effort': args.effort, 'prompt': prompt}, sort_keys=True))
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'prompt.txt').write_text(prompt)
    reply = folder / 'reply.txt'
    for attempt in range(2):
        try:
            level = quota(args.provider, args.quota_cap)
        except Exception as error:
            STOP.set()
            return 'quota: ' + str(error)
        receipt = {'input_sha256': fingerprint, 'status': 'started', 'model': f'{args.provider}/{args.model}', 'effort': args.effort,
                   'paid_api_charge_usd': 0, 'quota_used_percent_before': level, 'attempt': attempt + 1,
                   'started_at': datetime.now(timezone.utc).isoformat()}
        save(folder / 'receipt.json', receipt)
        neutral = base.parent / '_neutral' / f't{threading.get_ident()}'
        neutral.mkdir(parents=True, exist_ok=True)
        command = [sys.executable, str(WRAPPER), '--provider', args.provider, '--model', args.model, '--effort', args.effort,
                   '--prompt-file', str(folder / 'prompt.txt'), '--out', str(reply), '--neutral-cwd', str(neutral), '--timeout', str(args.timeout)]
        try:
            proc = subprocess.run(command, capture_output=True, text=True, timeout=args.timeout + 120)
        except subprocess.TimeoutExpired:
            receipt.update(status='error', error='wrapper timeout')
            save(folder / 'receipt.json', receipt)
            return 'error: timeout'
        usage_path = folder / 'reply.usage.json'
        usage = json.loads(usage_path.read_text()) if usage_path.exists() else {}
        receipt.update(returncode=proc.returncode, usage=usage)
        text = reply.read_text() if reply.exists() else ''
        if proc.returncode or not text.strip():
            error = (usage.get('error') or proc.stderr or 'empty')[:400]
            receipt.update(status='error', error=error)
            save(folder / 'receipt.json', receipt)
            if args.provider == 'anthropic' and 'provider.auth' in error and 'ANTHROPIC_API_KEY is not set' in error and attempt == 0:
                save(folder / ('subscription_auth_error_' + str(time.time_ns()) + '.json'), receipt)
                time.sleep(30)
                continue
            if proc.returncode == 3 and not any(t in error for t in TRANSPORT):
                STOP.set()
                return 'stop: ' + error[:100]
            if any(t in error for t in TRANSPORT) and attempt == 0:
                time.sleep(30)
                continue
            return 'error: ' + error[:100]
        svg = extract_svg(text)
        if not svg:
            receipt.update(status='no_svg')
            save(folder / 'receipt.json', receipt)
            return 'no_svg'
        svg_path.write_text(svg)
        receipt.update(status='ok', finished_at=datetime.now(timezone.utc).isoformat(), svg_chars=len(svg))
        save(folder / 'receipt.json', receipt)
        try:
            render(svg_path, folder / 'redraw.png', height)
        except Exception as error:
            receipt['render_error'] = str(error)[:200]
            save(folder / 'receipt.json', receipt)
        return 'ok'
    return 'error'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--provider', required=True, choices=['openai', 'anthropic'])
    ap.add_argument('--model', required=True)
    ap.add_argument('--effort', default='low')
    ap.add_argument('--workers', type=int, default=4)
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--out-name', default='bench_v1')
    ap.add_argument('--timeout', type=int, default=1200)
    ap.add_argument('--quota-cap', type=int, default=85, help='stop when a weekly window reaches this percent')
    args = ap.parse_args()
    rows = [r for r in json.loads((HINTS / 'rows.json').read_text()) if not r['no_paper_text']]
    frozen = {f['id']: f for f in json.loads((ROOT / 'browser/frozen_selection.json').read_text())['figures']}
    hints = json.loads((HINTS / 'hints_all.json').read_text())
    if args.limit:
        rows = rows[:args.limit]
    base = ROOT / 'runs' / args.out_name / f'{args.provider}__{args.model}'
    base.mkdir(parents=True, exist_ok=True)
    counts, done = {}, [0]

    def task(item):
        index, row = item
        result = one(args, row, frozen[row['id']], hints, base, index % args.workers)
        with LOCK:
            key = result.split(':')[0]
            counts[key] = counts.get(key, 0) + 1
            done[0] += 1
            print(f'{done[0]:3}/{len(rows)} {row["id"][:34]:36} {result[:90]}', flush=True)
        return result

    with ThreadPoolExecutor(args.workers) as pool:
        list(pool.map(task, enumerate(rows)))
    print('summary', json.dumps(counts), flush=True)
    sys.exit(3 if STOP.is_set() else 0)


if __name__ == '__main__':
    main()
