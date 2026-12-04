#!/usr/bin/env python3
"""Track A generation: one user message per (row, model, sample), via OpenRouter, no system prompt.

usage: generate.py [--rows id,id] [--models id,id] [--samples 3] [--workers 8] [--effort high] [--root runs/A] [--dry-run]
Outputs: <root>/<row>/<model_slug>/s<k>.svg|.json  (json holds raw reply, usage, cost, format status, effort). Default root runs/A.
Resumable: existing .json files are skipped. Every request is logged in runs/ledger.jsonl (harness/ledger.py).
"""
import argparse, hashlib, json, os, re, sys, threading, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger

ROOT = Path(__file__).resolve().parent.parent
MODELS = {  # id -> (openrouter slug, provider label)
    "fable-5.2":   ("anthropic/claude-fable-5.2", "Anthropic"),
    "opus-5.5":    ("anthropic/claude-opus-5.5", "Anthropic"),
    "gpt-6.1-sol": ("openai/gpt-6.1-sol", "OpenAI"),
    "gpt-6-astra": ("openai/gpt-6-astra", "OpenAI"),
    "gemini-4-carbon": ("google/gemini-4-carbon", "Google"),
    "grok-4.7":    ("x-ai/grok-4.7", "xAI"),
    "kimi-k3.1-pro": ("moonshotai/kimi-k3.1-pro", "Moonshot"),
}
PILOT_MODELS = {  # cost pilot (runs/pilot): selectable with --models, not part of the default roster
    "gpt-6-luna": ("openai/gpt-6-luna", "OpenAI"),
    "deepseek-v4.1-flash": ("deepseek/deepseek-v4.1-flash", "DeepSeek"),
    "haiku-5.5": ("anthropic/claude-haiku-5.5", "Anthropic"),
    "sonnet-5.5": ("anthropic/claude-sonnet-5.5", "Anthropic"),
    "qwen3.8-flash": ("qwen/qwen3.8-flash", "Alibaba"),
}
EFFORTS = ("none", "low", "medium", "high")
FLOOR_PX, SUB_FLOOR_PX = 16, 11  # 0.010 and 0.007 of the 1600 px canvas width, from docs/scoring_spec.md
MAX_TOKENS = 48000  # protocol amendment 2026-11-11: length failures are re-run once with --max-tokens 100000


def load_task_template(version='v1'):
    if version not in ('v1', 'v2'):
        raise ValueError('unknown generation prompt version')
    md = (ROOT / "prompts/generation_task.md").read_text()
    m = re.search(r"## Track A.*?```text\n(.*?)\n```", md, re.S)
    template = m.group(1)
    if version == 'v2':
        addition = (ROOT / 'prompts/generation_task_v2.md').read_text()
        sentence = re.search(r'## Additional instruction\n\n```text\n(.*?)\n```', addition, re.S).group(1)
        template = template.replace('Draw a scientific figure as an SVG.',
                                    'Draw a scientific figure as an SVG.\n\n' + sentence, 1)
    return template


def ensure_prompt_protocol(root, version, template, write=False):
    """Keep old/new task framing out of each other's resumable output trees."""
    manifest = {'prompt_version': version, 'template_sha256': hashlib.sha256(template.encode()).hexdigest()}
    path = Path(root) / 'generation_protocol.json'
    if path.exists():
        if json.loads(path.read_text()) != manifest:
            raise ValueError('Prompt protocol changed; select a fresh --root rather than mix versions')
    for gen in Path(root).glob('*/*/s*.json'):
        if re.fullmatch(r's\d+\.json', gen.name):
            metadata = json.loads(gen.read_text())
            if metadata.get('prompt_version', 'v1') != version:
                raise ValueError('Existing outputs use another prompt version; select a fresh --root')
            if metadata.get('template_sha256', manifest['template_sha256']) != manifest['template_sha256']:
                raise ValueError('Existing outputs use another prompt template; select a fresh --root')
    if write and not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(manifest, indent=2) + '\n')
    return manifest


def spec_constants():
    t = (ROOT / "docs/scoring_spec.md").read_text()
    out = {}
    for k in ("FLOOR_PX", "SUB_FLOOR_PX"):
        m = re.search(rf"{k}\s*[=:|]\s*`?(\d+)", t)
        if m:
            out[k] = int(m.group(1))
    return out


def brief_text(path):
    t = Path(path).read_text()
    return re.search(r"<!-- BRIEF START -->\n(.*?)\n<!-- BRIEF END -->", t, re.S).group(1)


def build_prompt(tmpl, row, floor, sub):
    h = row["canvas"]["height"]
    w = row["canvas"]["width"]
    p = tmpl
    for k, v in {"{{BRIEF}}": brief_text(ROOT / row["paths"]["brief"]), "{{CANVAS_W}}": str(w), "{{CANVAS_H}}": str(h),
                 "{{FLOOR_PX}}": str(floor), "{{SUB_FLOOR_PX}}": str(sub)}.items():
        p = p.replace(k, v)
    assert "{{" not in p, "unfilled placeholder"
    return p


def extract_svg(text):
    t = re.sub(r"^```[a-z]*\n|\n```$", "", text.strip())
    a, b = t.find("<svg"), t.rfind("</svg>")
    return t[a:b + 6] if a != -1 and b != -1 else None


def format_check(svg, w, h):
    if svg is None:
        return "no_svg"
    if not re.search(rf'viewBox="0 0 {w} {h}"', svg):
        return "bad_viewbox"
    for bad in ("<image", "<script", "<foreignObject", "<animate", "<set "):
        if bad in svg:
            return "forbidden:" + bad.strip("<")
    if re.search(r'(href|src)\s*=\s*"(?!#)', svg) or "@import" in svg or "url(http" in svg:
        return "external_ref"
    if "<text" not in svg:
        return "no_text"
    try:
        import xml.dom.minidom as md
        md.parseString(svg)
    except Exception:
        return "xml_error"
    return "ok"


def call(slug, prompt, key, max_tokens=MAX_TOKENS, effort="high", meta=None):
    body = {"model": slug, "messages": [{"role": "user", "content": prompt}], "max_tokens": max_tokens,
            "reasoning": {"effort": effort}, "usage": {"include": True}, "stream": True}
    req = urllib.request.Request("https://openrouter.ai/api/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    last = None
    for attempt in range(3):
        lc = ledger.Call(purpose="generate", model=slug, max_tokens=max_tokens, effort=effort, attempt=attempt, **(meta or {}))
        try:
            text, usage, finish = [], None, None
            with urllib.request.urlopen(req, timeout=300) as resp:  # timeout applies per read; keep-alives reset it
                for raw in resp:
                    line = raw.decode().strip()
                    if not line.startswith("data:") or line == "data: [DONE]":
                        continue
                    ev = json.loads(line[5:])
                    lc.got_id(ev.get("id"))
                    if ev.get("error"):
                        raise RuntimeError(json.dumps(ev["error"])[:300])
                    for ch in ev.get("choices") or []:
                        text.append((ch.get("delta") or {}).get("content") or "")
                        finish = ch.get("finish_reason") or finish
                    usage = ev.get("usage") or usage
            lc.end(usage, finish)
            return {"choices": [{"message": {"content": "".join(text)}, "finish_reason": finish}], "usage": usage}
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}: {e.read().decode()[:300]}"
            lc.end(None, None, "error", last)
            if e.code in (400, 401, 403, 404):
                break
        except Exception as e:
            last = repr(e)
            lc.end(None, None, "error", last)
        time.sleep(5 * (attempt + 1))
    return {"error": last}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows"); ap.add_argument("--models"); ap.add_argument("--samples", type=int, default=3)
    ap.add_argument("--workers", type=int, default=8); ap.add_argument("--max-tokens", type=int, default=MAX_TOKENS); ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--effort", default="high", choices=EFFORTS); ap.add_argument("--root", default="runs/A")
    ap.add_argument('--prompt-version', choices=['v1', 'v2'], default='v2')
    a = ap.parse_args()
    floor, sub = FLOOR_PX, SUB_FLOOR_PX
    tmpl = load_task_template(a.prompt_version)
    rows = json.load(open(ROOT / "rows/index.json"))["rows"]
    rows = [r for r in rows if r["complexity"].get("headline_eligible", True)]
    if a.rows:
        rows = [r for r in rows if r["row_id"] in a.rows.split(",")]
    pool = {**MODELS, **PILOT_MODELS} if a.models else MODELS  # the default roster is the first run's
    models = {k: v for k, v in pool.items() if not a.models or k in a.models.split(",")}
    root = (ROOT / a.root).resolve()
    protocol = ensure_prompt_protocol(root, a.prompt_version, tmpl)
    jobs = []
    for r in rows:
        prompt = build_prompt(tmpl, r, floor, sub)
        for mid, (slug, _) in models.items():
            for k in range(1, a.samples + 1):
                out = root / r["row_id"] / mid / f"s{k}"
                if out.with_suffix(".json").exists():
                    continue
                jobs.append((r, mid, slug, k, out, prompt))
    print(f"{len(jobs)} jobs, floor={floor}/{sub}, prompt chars ~{len(jobs[0][5]) if jobs else 0}")
    if a.dry_run:
        return
    if not jobs:
        return
    ensure_prompt_protocol(root, a.prompt_version, tmpl, write=True)
    key = os.environ['OPENROUTER_API_KEY']
    lock = threading.Lock()

    def run(j):
        r, mid, slug, k, out, prompt = j
        t0 = time.time()
        resp = call(slug, prompt, key, a.max_tokens, a.effort, {"row": r["row_id"], "sample": k, "tag": a.root})
        text = ((resp.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
        svg = extract_svg(text)
        status = format_check(svg, r["canvas"]["width"], r["canvas"]["height"]) if "error" not in resp else "api_error"
        out.parent.mkdir(parents=True, exist_ok=True)
        if svg and status == "ok":
            out.with_suffix(".svg").write_text(svg)
        out.with_suffix(".json").write_text(json.dumps({
            "row": r["row_id"], "model": mid, "slug": slug, "sample": k, "track": "A", "format_status": status,
            "effort": a.effort, "max_tokens": a.max_tokens, "seconds": round(time.time() - t0, 1), "usage": resp.get("usage"), "error": resp.get("error"),
            "prompt_version": a.prompt_version, "template_sha256": protocol['template_sha256'],
            "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
            "finish_reason": ((resp.get("choices") or [{}])[0]).get("finish_reason"), "reply": text}, indent=1))
        with lock:
            u = resp.get("usage") or {}
            print(f"{r['row_id']:>14} {mid:>16} s{k} {status:>14} {round(time.time()-t0):>4}s cost={u.get('cost')}", flush=True)

    with ThreadPoolExecutor(a.workers) as ex:
        for f in as_completed([ex.submit(run, j) for j in jobs]):
            f.result()


if __name__ == "__main__":
    main()
