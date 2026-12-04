#!/usr/bin/env python3
"""Run the flaw judge and the question judge on every rendered candidate, through OpenRouter. Standard library only.

usage: judge.py [--track A] [--root runs/A] [--rows a,b] [--models a,b] [--candidates row/model/sN,...] [--limit N] [--roles flaws]
                [--judges id,id] [--workers 6] [--retry-failed] [--dry-run]
Default role: flaws only (the question judge is off since 2026-11-11; pass --roles flaws,questions to run it). --judges gpt-6.1-sol runs
one judge only. --root points at another candidate tree (runs/pilot/low): no published-figure candidates are added there.
Every request is logged in runs/ledger.jsonl (harness/ledger.py).
Candidates: every runs/<track>/<row>/<model>/sN.png with an sN.metrics.json and format_status ok, plus the published figure of
each headline row as model `original` (rasterized to the canvas, metrics null). Format failures get no judge calls.
Output: runs/<track>/<row>/<model>/sN.judge_<role>_<judge>.json with every raw reply and the parsed report.
Resumable: an existing file is skipped unless its call failed at the API level (or --retry-failed for invalid reports).
Needs OPENROUTER_API_KEY. The prompts are taken verbatim from prompts/judge_flaws.md and prompts/judge_questions.md.

TODO: the question judge's no-image baseline (prompts/judge_questions.md, "Question filter") is not implemented. Every rubric
question is asked; none is dropped or regenerated.
"""
import argparse, base64, copy, hashlib, http.client, json, os, random, re, shutil, socket, struct, subprocess, sys, threading, time, zlib
import urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from score import C, ROOT, brief_text, thresholds
import ledger

JUDGE_MODELS = {  # judge id -> OpenRouter slug; one model per family (JUDGES in docs/scoring_spec.md)
    "gpt-6.1-sol": "openai/gpt-6.1-sol",
    "kimi-k3.1-pro": "moonshotai/kimi-k3.1-pro",  # replaces gemini-4-carbon (too lenient and noisy as a judge, 2026-11-11); not yet validated as a judge
    "opus-5.5": "anthropic/claude-opus-5.5",
}
assert len(JUDGE_MODELS) == C["JUDGES"]
API_URL = "https://openrouter.ai/api/v1/chat/completions"
TIMEOUT_S, API_RETRIES = 600, 3   # retries on 5xx, 408, 429 and network errors
MAX_TOKENS = {"flaws": 64000, "questions": 16000}
REASONING_EFFORT = "medium"
MAX_CROPS = 12                    # crops attached per call; findings beyond that get "crop": null
ORIGINAL = "original"
CACHE = False                     # --cache: explicit prompt-cache breakpoint before METRICS (see docs/cost_model.md, 1c)
CACHE_CUT = "\n\nMETRICS:\n<<<METRICS"


# ---------------------------------------------------------------- prompts

def md_block(md, heading, lang):
    m = re.search(rf"^## {re.escape(heading)}\n\n```{lang}\n(.*?)\n```$", md, re.S | re.M)
    assert m, f"block not found: {heading}"
    return m.group(1)


def load_prompts():
    out = {}
    for role, name in (("flaws", "judge_flaws.md"), ("questions", "judge_questions.md")):
        md = (ROOT / "prompts" / name).read_text()
        out[role] = {"system": md_block(md, "System prompt", "text"), "user": md_block(md, "User template", "text"),
                     "schema": json.loads(md_block(md, "Output JSON Schema", "json"))}
    return out


def fill(template, values):
    """Replace every {{NAME}} once; inserted text is not scanned again (a BRIEF can contain braces)."""
    missing = set(re.findall(r"\{\{(\w+)\}\}", template)) - set(values)
    assert not missing, f"unfilled placeholders: {missing}"
    return re.sub(r"\{\{(\w+)\}\}", lambda m: values[m.group(1)], template)


def image_part(path):
    b64 = base64.b64encode(Path(path).read_bytes()).decode()
    return {"type": "image_url", "image_url": {"url": "data:image/png;base64," + b64, "detail": "high"}}


def crop_box(finding, W, H):
    """The region render.py cropped for a finding (crop_png there): the finding box padded by 40 px, clipped to the canvas."""
    b, pad = finding["box"], 40
    x, y = max(0, b[0] - pad), max(0, b[1] - pad)
    return [round(v) for v in (x, y, max(min(W - x, b[2] + 2 * pad), 60), max(min(H - y, b[3] + 2 * pad), 60))]


def flaw_request(cand, prompts):
    row, rubric = cand["row_meta"], cand["rubric"]
    W, H = row["canvas"]["width"], row["canvas"]["height"]
    metrics, crops = None, []
    mp = cand["base"].parent / (cand["base"].name + ".metrics.json")
    if mp.exists():
        metrics = json.load(open(mp))
        names = {}
        for f in metrics["findings"]:
            m = re.search(r"crop_\d+", f.get("crop") or "")
            path = cand["base"].parent / f["crop"] if m else None
            if m and path.exists() and (m.group(0) in names or len(crops) < MAX_CROPS):
                if m.group(0) not in names:
                    names[m.group(0)] = True
                    crops.append((m.group(0), path, crop_box(f, W, H)))
                f["crop"] = m.group(0)
            else:
                f["crop"] = None
    view = {k: rubric[k] for k in ("summary", "content_items", "reading_structure", "contradiction_checks", "do_not_penalize")}
    index = "; ".join(f"image {k + 2} = {name}, box {box}" for k, (name, _, box) in enumerate(crops)) or "none"
    text = fill(prompts["flaws"]["user"], {
        "DIAGRAM_ID": row["row_id"], "CANVAS_W": str(W), "CANVAS_H": str(H), "THRESHOLDS_JSON": json.dumps(thresholds(W)),
        "BRIEF": brief_text(ROOT / row["paths"]["brief"]), "RUBRIC_JUDGE_VIEW_JSON": json.dumps(view, indent=1, ensure_ascii=False),
        "METRICS_JSON_OR_NULL": json.dumps(metrics, ensure_ascii=False), "CROP_INDEX": index})
    content = [{"type": "text", "text": text}, image_part(cand["png"])] + [image_part(p) for _, p, _ in crops]
    ctx = {"rubric": rubric, "finding_ids": [f["id"] for f in metrics["findings"]] if metrics else [],
           "extra": {"crops_sent": [n for n, _, _ in crops], "metrics": metrics is not None}}
    return [{"role": "system", "content": prompts["flaws"]["system"]}, {"role": "user", "content": content}], ctx


def questions_block(questions, shown):
    out = []
    for q in questions:
        lines = [f"{q['id']} [{q['type']}] {q['question']}"]
        lines += [f"  {chr(65 + k)}. {opt}" for k, opt in enumerate(shown.get(q["id"], []))]
        out.append("\n".join(lines))
    return "\n\n".join(out)


def question_request(cand, judge, prompts):
    """One image, no BRIEF, no rubric. Question order and the option order of mc and order questions are shuffled per call
    with a recorded seed; score.py maps the letters back through `shown_options`."""
    questions = list(cand["rubric"]["questions"])  # TODO: the list filtered by the no-image baseline
    seed = int(hashlib.sha256(f"{cand['id']}|{judge}".encode()).hexdigest()[:8], 16)
    rng = random.Random(seed)
    rng.shuffle(questions)
    shown = {}
    for q in questions:
        if q["type"] in ("mc", "order"):
            shown[q["id"]] = rng.sample(q["options"], len(q["options"]))
    text = fill(prompts["questions"]["user"], {"QUESTIONS_BLOCK": questions_block(questions, shown)})
    ctx = {"rubric": cand["rubric"], "extra": {"shuffle_seed": seed, "question_order": [q["id"] for q in questions], "shown_options": shown}}
    return [{"role": "system", "content": prompts["questions"]["system"]},
            {"role": "user", "content": [{"type": "text", "text": text}, image_part(cand["png"])]}], ctx


# ---------------------------------------------------------------- reply parsing and validation

def parse_json(text):
    """Strip a markdown fence and anything around the first JSON object."""
    t = re.sub(r"\n```\s*$", "", re.sub(r"^```[a-zA-Z]*\s*\n", "", (text or "").strip()))
    a = t.find("{")
    if a < 0:
        return None, "no JSON object in the reply"
    try:
        obj, _ = json.JSONDecoder().raw_decode(t[a:])
    except json.JSONDecodeError as e:
        return None, f"invalid JSON: {e}"
    return (obj, None) if isinstance(obj, dict) else (None, "top level is not an object")


def resolve(schema, root):
    while "$ref" in schema:
        node = root
        for part in schema["$ref"].lstrip("#/").split("/"):
            node = node[part]
        schema = node
    return schema


ENUM_ALIASES = {"middle-center": "center", "centre": "center", "middle": "center", "center-center": "center", "middle-centre": "center"}


def fix_enum(v, schema, root, path, log):
    """A grid cell named "middle-center" (gpt-6.1-sol did this in 23 of 56 first-run flaw reports, each costing a full re-ask)
    is the cell "center". Only values in ENUM_ALIASES are touched."""
    schema = resolve(schema, root)
    if isinstance(v, str) and "enum" in schema and v not in schema["enum"] and ENUM_ALIASES.get(v) in schema["enum"]:
        log.append(f"{path}: '{v}' read as '{ENUM_ALIASES[v]}'")
        return ENUM_ALIASES[v]
    return v


def repair(v, schema, root, path, log):
    """Harmless deviations are fixed and logged instead of re-asked: properties the schema does not know are removed,
    a missing property that may be null is set to null, a grid cell alias is replaced by its cell."""
    schema = resolve(schema, root)
    if isinstance(v, dict) and "properties" in schema:
        for k in [k for k in v if k not in schema["properties"]]:
            if schema.get("additionalProperties") is False:
                del v[k]
                log.append(f"{path}: removed unknown property '{k}'")
        for k, s in schema["properties"].items():
            s = resolve(s, root)
            if k not in v and (None in s.get("enum", []) or "null" in (s.get("type") if isinstance(s.get("type"), list) else [])):
                v[k] = None
                log.append(f"{path}: missing nullable '{k}' set to null")
            if k in v:
                v[k] = fix_enum(v[k], s, root, f"{path}.{k}", log)
                repair(v[k], s, root, f"{path}.{k}", log)
    elif isinstance(v, list) and "items" in schema:
        for i, x in enumerate(v):
            v[i] = fix_enum(x, schema["items"], root, f"{path}[{i}]", log)
            repair(v[i], schema["items"], root, f"{path}[{i}]", log)


def type_ok(v, t):
    return {"object": isinstance(v, dict), "array": isinstance(v, list), "string": isinstance(v, str), "null": v is None,
            "boolean": isinstance(v, bool), "integer": isinstance(v, int) and not isinstance(v, bool),
            "number": isinstance(v, (int, float)) and not isinstance(v, bool)}[t]


def validate_schema(v, schema, root, path, errs):
    """The subset of JSON Schema the two judge schemas use."""
    schema = resolve(schema, root)
    if "enum" in schema and not any(v == e and type(v) is type(e) for e in schema["enum"]):
        errs.append(f"{path}: {json.dumps(v)[:60]} is not one of {json.dumps(schema['enum'])[:160]}")
        return
    if "type" in schema:
        types = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(type_ok(v, t) for t in types):
            errs.append(f"{path}: expected {' or '.join(types)}")
            return
    if isinstance(v, str):
        if len(v) < schema.get("minLength", 0):
            errs.append(f"{path}: empty string")
        if "pattern" in schema and not re.search(schema["pattern"], v):
            errs.append(f"{path}: '{v[:40]}' does not match {schema['pattern']}")
    if isinstance(v, dict):
        for k in schema.get("required", []):
            if k not in v:
                errs.append(f"{path}: missing '{k}'")
        for k, x in v.items():
            if k in schema.get("properties", {}):
                validate_schema(x, schema["properties"][k], root, f"{path}.{k}", errs)
            elif schema.get("additionalProperties") is False:
                errs.append(f"{path}: unknown property '{k}'")
    if isinstance(v, list) and "items" in schema:
        for i, x in enumerate(v):
            validate_schema(x, schema["items"], root, f"{path}[{i}]", errs)


def check_ids(got, expected, what, errs):
    cnt = {}
    for g in got:
        cnt[g] = cnt.get(g, 0) + 1
    for g, n in cnt.items():
        if g not in expected:
            errs.append(f"{what}: unknown id '{g}'")
        elif n > 1:
            errs.append(f"{what}: id '{g}' appears {n} times")
    missing = [e for e in expected if e not in cnt]
    if missing:
        errs.append(f"{what}: missing ids {missing}")


def validate_flaw_report(rep, schema, ctx):
    """prompts/judge_flaws.md, "1. Validate the report"."""
    errs = []
    validate_schema(rep, schema, schema, "$", errs)
    if errs:
        return errs
    rubric = ctx["rubric"]
    check_ids([g["item_id"] for g in rep["item_grades"]], [i["id"] for i in rubric["content_items"]], "item_grades", errs)
    check_ids([c["check_id"] for c in rep["contradiction_checks"]], [c["id"] for c in rubric["contradiction_checks"]], "contradiction_checks", errs)
    check_ids([v["finding_id"] for v in rep["metric_verdicts"]], ctx["finding_ids"], "metric_verdicts", errs)
    for g in rep["item_grades"]:
        if g["grade"] == 0 and g["zero_reason"] is None:
            errs.append(f"item_grades {g['item_id']}: grade 0 needs a zero_reason")
        if g["grade"] != 0 and g["zero_reason"] is not None:
            errs.append(f"item_grades {g['item_id']}: zero_reason must be null unless the grade is 0")
    for v in rep["metric_verdicts"]:
        if v["verdict"] == "confirmed" and not v["flaw_id"]:
            errs.append(f"metric_verdicts {v['finding_id']}: a confirmed finding needs the flaw_id of the flaw that carries it")
    return errs


def validate_question_report(rep, schema, ctx):
    """Unknown or repeated ids are rejected. A missing entry is not: it is scored as incorrect."""
    errs = []
    validate_schema(rep, schema, schema, "$", errs)
    if errs:
        return errs
    known = [q["id"] for q in ctx["rubric"]["questions"]]
    ids = [a["id"] for a in rep["answers"]]
    errs += [f"answers: unknown id '{i}'" for i in ids if i not in known]
    errs += [f"answers: id '{i}' appears more than once" for i in sorted({i for i in ids if ids.count(i) > 1})]
    return errs


VALIDATORS = {"flaws": validate_flaw_report, "questions": validate_question_report}


# ---------------------------------------------------------------- API

def with_cache_breakpoint(body, slug, session):
    """Split the first user text block at METRICS: everything before it (system prompt, BRIEF, rubric) is the same for every candidate of a row,
    so it is cached and re-read at about a tenth of the input price. The shipped prompt text is unchanged. OpenAI models need explicit mode:
    otherwise only the identical whole prompt is a cache hit."""
    msgs = [dict(m) for m in body["messages"]]
    user = msgs[-1]
    blocks = user["content"]
    if not (isinstance(blocks, list) and blocks and blocks[0].get("type") == "text" and CACHE_CUT in blocks[0]["text"]) or slug.split("/")[0] not in ("openai", "anthropic"):
        return body
    t = blocks[0]["text"]
    k = t.index(CACHE_CUT)
    mark = {"cache_control": {"type": "ephemeral"}} if slug.startswith("anthropic/") else {"prompt_cache_breakpoint": {"mode": "explicit"}}
    user["content"] = [{"type": "text", "text": t[:k], **mark}, {"type": "text", "text": t[k:]}] + blocks[1:]
    body = {**body, "messages": msgs, "session_id": "diagram-bench-" + session}
    if slug.startswith("openai/"):
        body["prompt_cache_options"] = {"mode": "explicit", "ttl": "30m"}
    return body


def chat(slug, messages, key, max_tokens, meta=None):
    """One chat completion, streamed so that the timeout applies per read and a slow judge is not cut off."""
    body = {"model": slug, "messages": messages, "max_tokens": max_tokens, "reasoning": {"effort": REASONING_EFFORT},
            "usage": {"include": True}, "stream": True}
    if CACHE:
        body = with_cache_breakpoint(body, slug, (meta or {}).get("row", ""))
    data = json.dumps(body).encode()
    retryable = lambda code: not isinstance(code, int) or code >= 500 or code in (408, 429)
    last = None
    for attempt in range(1 + API_RETRIES):
        if attempt:
            time.sleep(8 * attempt)
        req = urllib.request.Request(API_URL, data=data, headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
        text, usage, finish, err = [], None, None, None
        lc = ledger.Call(purpose="judge", model=slug, max_tokens=max_tokens, effort=REASONING_EFFORT, attempt=attempt, **(meta or {}))
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
                for raw in resp:
                    line = raw.decode(errors="replace").strip()
                    if not line.startswith("data:") or line == "data: [DONE]":
                        continue
                    ev = json.loads(line[5:])
                    lc.got_id(ev.get("id"))
                    err = ev.get("error") or err
                    for ch in ev.get("choices") or []:
                        text.append((ch.get("delta") or {}).get("content") or "")
                        finish = ch.get("finish_reason") or finish
                        err = ch.get("error") or err
                    usage = ev.get("usage") or usage
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}: {e.read().decode(errors='replace')[:300]}"
            lc.end(None, None, "error", last)
            if retryable(e.code):
                continue
            break
        except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError, http.client.HTTPException, json.JSONDecodeError) as e:
            last = repr(e)[:300]
            lc.end(usage, finish, "error", last)
            continue
        if err:
            last = json.dumps(err)[:300]
            lc.end(usage, finish, "error", last)
            if retryable(err.get("code") if isinstance(err, dict) else None):
                continue
            break
        lc.end(usage, finish)
        return {"text": "".join(text), "finish_reason": finish, "usage": usage}
    return {"error": last}


def run_job(job, key, prompts):
    """One (candidate, role, judge) call. Unparseable JSON: one fresh retry. A report that fails validation is re-asked with the
    list of errors. At most MAX_REASKS extra calls in total, then the call is recorded as failed. Statuses: ok, invalid (failed
    validation), invalid_json, content_filter (provider refusal), api_error. score.py uses only ok reports."""
    cand, role, judge = job["cand"], job["role"], job["judge"]
    messages, ctx = flaw_request(cand, prompts) if role == "flaws" else question_request(cand, judge, prompts)
    schema = prompts[role]["schema"]
    attempts, parsed, status, reasks, json_retried = [], None, None, 0, False
    cur = messages
    t0 = time.time()
    while status is None:
        r = chat(JUDGE_MODELS[judge], cur, key, MAX_TOKENS[role],
                 {"row": cand["row"], "sample": cand["sample"], "role": role, "judge": judge, "candidate_model": cand["model"], "attempt_in_job": len(attempts)})
        att = {"reply": r.get("text"), "finish_reason": r.get("finish_reason"), "usage": r.get("usage"), "error": r.get("error")}
        attempts.append(att)
        if r.get("error"):
            status = "api_error"
            break
        obj, perr = parse_json(r["text"])
        if obj is None:
            att["parse_error"] = perr
            if r.get("finish_reason") == "content_filter":
                status = "content_filter"  # the provider refused the input; asking again does not help
                break
            if not json_retried and reasks < C["MAX_REASKS"]:
                json_retried, reasks, cur = True, reasks + 1, messages
                continue
            status = "invalid_json"
            break
        att["repairs"] = []
        repair(obj, schema, schema, "$", att["repairs"])
        errs = VALIDATORS[role](obj, schema, ctx)
        att["validation_errors"] = errs
        parsed = obj
        if not errs:
            status = "ok"
        elif reasks < C["MAX_REASKS"]:
            reasks += 1
            cur = messages + [{"role": "assistant", "content": r["text"]}, {"role": "user", "content":
                   "Your reply was rejected by the validator:\n- " + "\n- ".join(errs[:30]) +
                   "\nReturn the complete corrected JSON object and nothing else."}]
        else:
            status = "invalid"
    cost = sum((a.get("usage") or {}).get("cost") or 0 for a in attempts)
    out = {"row": cand["row"], "model": cand["model"], "sample": cand["sample"], "role": role, "judge": judge, "slug": JUDGE_MODELS[judge],
           "status": status, "seconds": round(time.time() - t0, 1), "cost": cost,
           "prompt_sha256": hashlib.sha256((messages[0]["content"] + messages[1]["content"][0]["text"]).encode()).hexdigest(),
           **ctx["extra"], "parsed": parsed, "attempts": attempts}
    job["path"].write_text(json.dumps(out, indent=1, ensure_ascii=False))
    return out


# ---------------------------------------------------------------- candidates

def _png_chunks(data):
    pos = 8
    while pos < len(data):
        n, typ = struct.unpack(">I4s", data[pos:pos + 8])
        yield typ, data[pos + 8:pos + 8 + n]
        pos += 12 + n


def flatten_png_on_white(path):
    """Composite an 8-bit RGBA PNG on white, in place. A judge model would otherwise pick its own background for transparent pixels."""
    data = path.read_bytes()
    chunks = list(_png_chunks(data))
    w, h, depth, ctype, _, _, interlace = struct.unpack(">IIBBBBB", chunks[0][1])
    if ctype != 6:
        return False
    assert depth == 8 and interlace == 0, "only 8-bit non-interlaced RGBA is handled"
    raw = zlib.decompress(b"".join(c for t, c in chunks if t == b"IDAT"))
    stride, bpp = w * 4, 4
    prev, rows = bytearray(stride), []
    for y in range(h):
        ft = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        if ft == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 255
        elif ft == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif ft == 3:
            for i in range(stride):
                line[i] = (line[i] + (((line[i - bpp] if i >= bpp else 0) + prev[i]) >> 1)) & 255
        elif ft == 4:
            for i in range(stride):
                a, b, c = (line[i - bpp] if i >= bpp else 0), prev[i], (prev[i - bpp] if i >= bpp else 0)
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        prev = line
        alpha = line[3::4]
        rgb = bytearray(w * 3)
        for ch in range(3):
            rgb[ch::3] = bytes((c * a + 255 * (255 - a) + 127) // 255 for c, a in zip(line[ch::4], alpha))
        rows.append(b"\x00" + bytes(rgb))
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    path.write_bytes(data[:8] + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(b"".join(rows), 6)) + chunk(b"IEND", b""))
    return True


def prepare_original(row, root):
    """The published figure as one more candidate: scaled to the canvas, on white, as <root>/<row>/original/s1.png."""
    d = root / row["row_id"] / ORIGINAL
    png = d / "s1.png"
    if png.exists() and (d / "s1.json").exists():
        return
    assert shutil.which("sips"), "sips (macOS) is needed to scale the published figure"
    d.mkdir(parents=True, exist_ok=True)
    W, H = row["canvas"]["width"], row["canvas"]["height"]
    subprocess.run(["sips", "-s", "format", "png", "-z", str(H), str(W), str(ROOT / row["paths"]["figure"]), "--out", str(png)],
                   check=True, capture_output=True)
    flat = flatten_png_on_white(png)
    (d / "s1.json").write_text(json.dumps({"row": row["row_id"], "model": ORIGINAL, "sample": 1, "track": "A", "format_status": "ok",
                                           "source": row["paths"]["figure"], "flattened_alpha": flat}, indent=1))


def find_candidates(root, rows):
    out = []
    for row in rows:
        rubric = json.load(open(ROOT / row["paths"]["rubric"]))
        for gen in sorted((root / row["row_id"]).glob("*/s*.json")):
            if not re.fullmatch(r"s\d+\.json", gen.name):
                continue
            base, model = gen.with_suffix(""), gen.parts[-2]
            png = base.parent / (base.name + ".png")
            if json.load(open(gen)).get("format_status") != "ok" or not png.exists():
                continue  # format failures get no judge calls; unrendered candidates wait for render.py
            if model != ORIGINAL and not (base.parent / (base.name + ".metrics.json")).exists():
                continue
            out.append({"id": f"{row['row_id']}/{model}/{base.name}", "row": row["row_id"], "model": model, "sample": int(base.name[1:]),
                        "base": base, "png": png, "row_meta": row, "rubric": rubric})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--track", default="A"); ap.add_argument("--rows"); ap.add_argument("--models"); ap.add_argument("--candidates")
    ap.add_argument("--limit", type=int); ap.add_argument("--roles", default="flaws"); ap.add_argument("--root"); ap.add_argument("--judges")
    ap.add_argument("--workers", type=int, default=6); ap.add_argument("--retry-failed", action="store_true")
    ap.add_argument("--dry-run", action="store_true"); ap.add_argument("--cache", action="store_true")
    a = ap.parse_args()
    global CACHE
    CACHE = a.cache
    rows = [r for r in json.load(open(ROOT / "rows/index.json"))["rows"] if r["complexity"].get("headline_eligible", True)]
    if a.rows:
        rows = [r for r in rows if r["row_id"] in a.rows.split(",")]
    root = (ROOT / a.root).resolve() if a.root else ROOT / "runs" / a.track
    if not a.root:
        for r in rows:
            prepare_original(r, root)
    cands = find_candidates(root, rows)
    if a.models:
        cands = [c for c in cands if c["model"] in a.models.split(",")]
    if a.candidates:
        cands = [c for c in cands if c["id"] in a.candidates.split(",")]
    if a.limit:
        cands = cands[:a.limit]
    judges = [j for j in JUDGE_MODELS if not a.judges or j in a.judges.split(",")]
    jobs = []
    for c in cands:
        for role in a.roles.split(","):
            for j in judges:
                path = c["base"].parent / f"{c['base'].name}.judge_{role}_{j}.json"
                if path.exists():
                    st = json.load(open(path)).get("status")
                    if st == "ok" or (st != "api_error" and not a.retry_failed):
                        continue
                jobs.append({"cand": c, "role": role, "judge": j, "path": path})
    print(f"{len(cands)} candidates, {len(jobs)} judge calls to run")
    if a.dry_run or not jobs:
        return
    key = os.environ["OPENROUTER_API_KEY"]
    prompts = load_prompts()
    lock, total = threading.Lock(), [0.0]

    def run(job):
        try:
            out = run_job(job, key, prompts)
        except Exception as e:  # a bug in one job must not lose the others
            out = {"status": f"harness_error: {e!r}"[:200], "seconds": 0, "cost": 0, "attempts": []}
        with lock:
            total[0] += out["cost"] or 0
            print(f"{job['cand']['id']:>34} {job['role']:>9} {job['judge']:>16} {out['status']:>12} {out['seconds']:>5}s "
                  f"calls={len(out['attempts'])} cost={out['cost']:.3f} total={total[0]:.2f}", flush=True)

    with ThreadPoolExecutor(a.workers) as ex:
        for f in as_completed([ex.submit(run, j) for j in jobs]):
            f.result()


if __name__ == "__main__":
    main()
