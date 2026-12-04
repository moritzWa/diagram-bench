#!/usr/bin/env python3
"""Visual-explanation pilot on the 50-row pilot images. Subscription only, no paid fallback, no model call without the quota guard.

Protocol: research/scoring/visual-explanation-protocol-nov29.md (read it first).
Judge: openai/gpt-6.2-astra, effort high. Image plus the row's SUBJECT FACTS only. Two independent passes per image.
Each of the eight agreed checks is rated no / partly / yes (1 / 0.5 / 0). There is no N/A rating.

Commands
  prepare    freeze plan.json (438 images, 876 calls), prompt v1, calibration manifest. No model call.
  run        canary -> calibration (32 calls) -> gate check -> freeze -> full run (876 calls) -> summary.
             Stops cleanly with state saved on quota guard, any call failure, or a failed gate. Rerun resumes.
  revise     the ONE allowed prompt revision after a failed gate: revise --prompt-file F --reason "..."
  summarize  rewrite summary.json and scores.json from saved reports. No model call.
  status     print state.json.
Exit codes of run: 0 complete, 3 stopped (quota or call failure; rerun resumes), 4 gate failed (needs revise, or final).
"""
import argparse
import difflib
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import defect_calibration as C

ROOT = C.ROOT
OUT = ROOT / "runs/visual_explain_pilot50_v1"
PROTOCOL = ROOT / "research/scoring/visual-explanation-protocol-nov29.md"
DEFECT = ROOT / "runs/defect_pilot50_v1"
FACTS_PATH = ROOT / "runs/bench_facts/facts_all.json"
FROZEN_SELECTION = ROOT / "browser/frozen_selection.json"
WRAPPER = ROOT / "subscription_test/run_opencode_model.py"

PROVIDER, MODEL, EFFORT = "openai", "gpt-6.2-astra", "high"
CALL_TIMEOUT = 1000
MAX_ATTEMPTS = 3
PARALLEL = 2
PASSES = (1, 2)
CHECKS = ("encoding", "connectors", "labels", "hierarchy", "layout", "quiet", "status", "mechanism")
CORE = CHECKS[:6]
CONDITIONAL = ("status", "mechanism")
POINTS = {"no": 0.0, "partly": 0.5, "yes": 1.0}
STOP = threading.Event()


class Blocked(Exception):
    """Quota guard refused the call. Nothing was spent."""


SYSTEM_V1 = """Rate how well one scientific or technical diagram communicates its subject visually.
The SUBJECT FACTS define the subject only. They are not a checklist to count: content retention is scored elsewhere.
Use only what is visible in the image. Do not guess who or what made it. Do not guess unreadable details.

Judge what the drawing carries, not how tidy it is. Credit goes to the visual means that carry the subject (position, grouping, containment, line and arrow meaning, shape, color, size, drawn structure, text that names or explains).
A clean, sparse drawing that leaves out distinctions, relations, locations or statuses that the SUBJECT FACTS involve has not carried them, so it cannot rate yes on the check that concerns them.
A dense figure is not penalized for complexity the subject requires.
Labeled boxes and arrows can be ideal and can earn yes on every check when they carry what the subject involves.
Icons, color, decoration, number of shapes or palette size earn no credit by themselves. Resemblance to a published look or layout earns no credit.

Do not judge rendering defects. Text collisions, clipping, low contrast, tiny type, overlapping marks, arrowhead construction, line routing, padding and alignment slips are counted by a separate drawing-defect score. Do not lower a rating for them. Treat text as missing only if you truly cannot tell what it says.

Rate each of the eight checks no, partly or yes. There is no not-applicable rating.
yes: this aspect is carried for the central subject, with at most local gaps.
partly: a substantial part is carried but a material gap remains.
no: little is carried, or the central part fails.

encoding: Where color, shape, size, line style or position differ, does the difference match a distinction the subject involves (type, role, state, magnitude, stage), and is the same thing styled the same way throughout? Variation that suggests groupings or differences the subject does not have is a gap. Uniform styling is yes only when the subject involves no distinctions that need visual separation.
connectors: Can a reader tell what each kind of line or arrow means (flow, causation, activation, inhibition, containment, association, direction) from context, a label or a legend? Different relationships that matter must not be drawn as one identical unmarked connector. Relations the subject states but the drawing leaves unconnected or meaning-free are a gap. Judge meaning only, not how the line is drawn.
labels: Is each element identified directly by a name beside it or a short leader, so the reader need not look up a code, a distant key or an unexpanded abbreviation? Judge the naming strategy only, not legibility or collisions.
hierarchy: Can a viewer tell where to start and what the main message is? Is the primary content more prominent than supporting content, with equal items looking equal?
layout: Are related items grouped and unrelated items separated? Does flow follow one direction, or a ring for a cycle? Where parts are compared, do they share structure and scale? Judge the communication structure, not spacing or alignment slips.
quiet: Do frames, backgrounds, legends, repeated connectors and decoration stay visually quieter than the primary content? Complexity the subject requires is not clutter. A sparse drawing is not quiet merely because it is sparse.
status: Where the subject facts mark claims as established, proposed, hypothetical, putative, uncertain or context dependent, does the drawing keep that difference visible (line style, fade, symbol, wording)? Set relevant to false only if the SUBJECT FACTS contain no such distinctions; then rate yes if the drawing does not invent certainty differences.
mechanism: Where the subject facts describe a spatial or physical setting or mechanism (location, compartments, containment, structure, geometry, transformation), does the drawing convey it through placement, containment, drawn structure or depicted change, and not only through a text label that names it? A text box saying "in the nucleus" does not carry location. Set relevant to false only if the SUBJECT FACTS involve no spatial or physical setting (abstract workflow, software, mathematics); then rate yes if the drawing does not pretend to a physical scene.
relevant (status and mechanism only) is descriptive. Decide it from the SUBJECT FACTS, never from what the image shows. It does not change your rating.

For every check give: a localized visible observation naming what you see and where; if the rating is not yes, the specific communication gap; uncertain true if you could not decide from the image, otherwise false.
Also list up to five clarity_observations: places where a reader would be unsure what something means. These are not scored and must not repeat rendering defects.

Return JSON only, in this shape:
{"criteria":{"encoding":{"rating":"yes","evidence":"...","gap":"","uncertain":false},"connectors":{...},"labels":{...},"hierarchy":{...},"layout":{...},"quiet":{...},"status":{"rating":"yes","evidence":"...","gap":"","uncertain":false,"relevant":true},"mechanism":{"rating":"yes","evidence":"...","gap":"","uncertain":false,"relevant":true}},"clarity_observations":["..."]}
These are experimental model judgments, not human-validated quality scores."""

# Owner statements only. NOT independent validation: the owner comparisons were seen while the rubric was shaped.
CAL_PAIRS = [
    {"id": "laptm4b", "tier": "strict", "figure_id": "pmc-PMC13662648-f4",
     "better": {"source": "browser:pmc-PMC13662648-f4"}, "worse": {"source": "runs/criteria_v3_compare/draw/pmc-PMC13662648-f4/redraw.png"},
     "owner_statement": "Moritz, 2026-11-19 (screenshot 2026-11-19_18-18-28.png): 'the left one is obv better but it scored the re-draw higher'. Left = published figure."},
    {"id": "ssd", "tier": "strict", "figure_id": "pmc-PMC13670170-f6",
     "better": {"source": "browser:pmc-PMC13670170-f6"}, "worse": {"source": "runs/criteria_v3_compare/draw/pmc-PMC13670170-f6/redraw.png"},
     "owner_statement": "Moritz, 2026-11-19 (same message, screenshot 2026-11-19_18-19-10.png): 'it gave the same rating even though the left one is like 10 times better at explaining the thing'. Left = published figure."},
    {"id": "baff", "tier": "strict", "figure_id": "pmc-PMC13752573-f1",
     "better": {"source": "runs/subscription_10/rows/pmc-PMC13752573-f1/reference.png"}, "worse": {"source": "runs/subscription_10/candidates/pmc-PMC13752573-f1/gpt-6.1-sol/s1.png"},
     "owner_statement": "Moritz's BAFF comparison, recorded as a human anchor in runs/subscription_10/visual_calibration_v2/README.md: the published figure depicts membrane context and ligand engagement, the redraw does not."},
    {"id": "atlas", "tier": "strict", "figure_id": "arxiv-2609.03843-f3",
     "better": {"source": "runs/subscription_10/rows/arxiv-2609.03843-f3/reference.png"}, "worse": {"source": "runs/subscription_10/candidates/arxiv-2609.03843-f3/gpt-6.1-sol/s1.png"},
     "owner_statement": "Moritz's spacecraft (ATLAS) comparison, recorded as a human anchor in runs/subscription_10/visual_calibration_v2/README.md."},
    {"id": "h3k18", "tier": "supporting", "figure_id": "pmc-PMC13744791-f3",
     "better": {"source": "runs/subscription_10/rows/pmc-PMC13744791-f3/reference.png"}, "worse": {"source": "runs/subscription_10/candidates/pmc-PMC13744791-f3/gpt-6.1-sol/s1.png"},
     "owner_statement": "Moritz skimmed and agreed the redraw fails depiction (runs/subscription_10/binary_check_v1/moritz_adjudication.json, 2026-11-18, skim-level provisional). The published figure draws membrane, nucleus and structures."},
    {"id": "erphagy", "tier": "supporting", "figure_id": "pmc-PMC13752564-f3",
     "better": {"source": "runs/subscription_10/rows/pmc-PMC13752564-f3/reference.png"}, "worse": {"source": "runs/subscription_10/candidates/pmc-PMC13752564-f3/gpt-6.1-sol/s1.png"},
     "owner_statement": "Same skim adjudication: redraw depiction false. The published figure draws virus, membrane receptors and organelles."},
    {"id": "iqp", "tier": "diagnostic", "figure_id": "arxiv-2611.05483-f1",
     "better": {"source": "runs/subscription_10/rows/arxiv-2611.05483-f1/reference.png"}, "worse": {"source": "runs/subscription_10/candidates/arxiv-2611.05483-f1/gpt-6.1-sol/s1.png"},
     "owner_statement": "No owner ordering. Both are boxes-and-arrows; skim label says redraw depiction false but the published figure is also a box diagram. Reported only, never gating."},
    {"id": "wheat", "tier": "diagnostic", "figure_id": "pmc-PMC13690664-f7",
     "better": {"source": "runs/subscription_10/rows/pmc-PMC13690664-f7/reference.png"}, "worse": {"source": "runs/subscription_10/candidates/pmc-PMC13690664-f7/gpt-6.1-sol/s1.png"},
     "owner_statement": "No owner ordering. Both are path diagrams; the published figure is also boxes. Reported only, never gating."},
]
GATE_RULES = {
    "strict_margin": 0.10, "supporting_margin": 0.05, "mean_margin_all_gating": 0.15,
    "strict_required": "all", "supporting_required_min": 1,
    "text": ("A pair is reproduced when the owner-better image's mean score (two passes averaged) exceeds the other's by at least the tier margin. "
             "Strict pairs also need the owner-better image ahead in BOTH passes separately. Gate passes when every strict pair is reproduced, "
             "at least one supporting pair is reproduced, and the mean margin over all strict and supporting pairs is at least 0.15. "
             "Diagnostic pairs are reported but never gate. Declared before any score exists."),
}


def sha(value):
    if isinstance(value, Path):
        value = value.read_bytes()
    elif isinstance(value, str):
        value = value.encode()
    return hashlib.sha256(value).hexdigest()


def save(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    temp.replace(path)


def load(path, default=None):
    path = Path(path)
    return json.loads(path.read_text()) if path.exists() else default


def system_path(version):
    return OUT / "prompts" / (version + ".system.txt")


def facts_prompt(facts):
    return "SUBJECT FACTS:\n" + "\n".join(f"{i + 1}. {f['fact']}" for i, f in enumerate(facts))


def parse(text):
    start, end = text.find("{"), text.rfind("}")
    data = json.loads(text[start:end + 1])
    criteria = data["criteria"]
    assert isinstance(criteria, dict) and set(criteria) == set(CHECKS), "criteria keys"
    for key in CHECKS:
        item = criteria[key]
        assert item.get("rating") in POINTS, key + " rating"
        assert isinstance(item.get("evidence"), str) and len(item["evidence"].strip()) >= 10, key + " evidence"
        assert isinstance(item.get("uncertain"), bool), key + " uncertain"
        assert isinstance(item.get("gap", ""), str), key + " gap"
        if item["rating"] != "yes":
            assert item.get("gap", "").strip(), key + " gap required when not yes"
        if key in CONDITIONAL:
            assert isinstance(item.get("relevant"), bool), key + " relevant"
    clarity = data.get("clarity_observations", [])
    assert isinstance(clarity, list) and all(isinstance(x, str) for x in clarity), "clarity_observations"
    data["clarity_observations"] = clarity
    return data


def applicable_checks(reports):
    """Core checks always count. status/mechanism count when at least half of all reports for the figure mark them relevant."""
    out = set(CORE)
    for key in CONDITIONAL:
        flags = [r["criteria"][key]["relevant"] for r in reports]
        if flags and sum(flags) * 2 >= len(flags):
            out.add(key)
    return out


def pass_score(report, applicable):
    values = [POINTS[report["criteria"][k]["rating"]] for k in CHECKS if k in applicable]
    return sum(values) / len(values)


def all8_score(report):
    return sum(POINTS[report["criteria"][k]["rating"]] for k in CHECKS) / len(CHECKS)


def score_group(passes, applicable):
    """passes: {1: report, 2: report}. Needs both passes; otherwise None."""
    if any(p not in passes for p in PASSES):
        return None
    scores = [pass_score(passes[p], applicable) for p in PASSES]
    means = {k: sum(POINTS[passes[p]["criteria"][k]["rating"]] for p in PASSES) / len(PASSES) for k in CHECKS if k in applicable}
    return {"pass_scores": scores, "mean_score": sum(scores) / len(scores), "criteria_means": means,
            "uncertain_checks": sum(passes[p]["criteria"][k]["uncertain"] for p in PASSES for k in CHECKS),
            "all8_pass_scores": [all8_score(passes[p]) for p in PASSES]}


def neutral_copy(src, convert=False):
    src = Path(src)
    if convert:
        from PIL import Image
        temp = OUT / "_img" / "_convert.png"
        temp.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(src) as im:
            im.convert("RGB").save(temp)
        data = temp.read_bytes()
        temp.unlink()
    else:
        data = src.read_bytes()
    digest = sha(data)
    dest = OUT / "_img" / (digest[:20] + ".png")
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        dest.write_bytes(data)
    return dest, digest


def calibration_images(manifest):
    """Flat list of calibration images: key, figure_id, pair id, role."""
    rows = []
    for pair in manifest["pairs"]:
        for role in ("better", "worse"):
            rows.append({"key": f"{pair['id']}_{role}", "pair": pair["id"], "role": role, "figure_id": pair["figure_id"], **pair[role]})
    return rows


def make_jobs(inputs, kind):
    """kind full: inputs = plan inputs. kind calibration: inputs = {key: image info}."""
    jobs = []
    for key, meta in inputs.items():
        for p in PASSES:
            jobs.append({"id": f"{key}__vx{p}", "key": key, "pass": p, "figure_id": meta["figure_id"], "image": meta["image"],
                         "image_sha256": meta["image_sha256"], "set": kind})
    return jobs


def prepare():
    if (OUT / "plan.json").exists():
        print("Frozen plan exists; unchanged")
        return
    defect = json.loads((DEFECT / "plan.json").read_text())
    audit = json.loads((DEFECT / "render_audit.json").read_text())
    invalid = {x["drawing"]: x for x in audit["invalid_outputs"]}
    facts = json.loads(FACTS_PATH.read_text())
    frozen = {f["id"]: f for f in json.loads(FROZEN_SELECTION.read_text())["figures"]}
    inputs = {}
    for name, meta in defect["inputs"].items():
        if name in invalid:
            continue
        src = DEFECT / "inputs" / name / "image.png"
        assert sha(src) == meta["image_sha256"], "image changed: " + name
        assert meta["figure_id"] in facts, "no facts: " + meta["figure_id"]
        dest, digest = neutral_copy(src)
        inputs[name] = {"figure_id": meta["figure_id"], "candidate": meta["candidate"], "image": str(dest), "image_sha256": digest,
                        "size": meta["size"], "facts_sha256": sha(json.dumps(facts[meta["figure_id"]], sort_keys=True))}
    assert len(inputs) == 438, f"expected 438 renderable images, got {len(inputs)}"
    system = OUT / "prompts" / "v1.system.txt"
    system.parent.mkdir(parents=True, exist_ok=True)
    system.write_text(SYSTEM_V1)
    manifest = {"scope": "Calibration only. Owner statements only. NOT independent validation of the judge.",
                "independent_validation": False, "gate_rules": GATE_RULES, "pairs": [], "created_at": time.time()}
    for pair in CAL_PAIRS:
        entry = {k: v for k, v in pair.items() if k not in ("better", "worse")}
        assert entry["figure_id"] in facts, "no facts for calibration " + entry["figure_id"]
        for role in ("better", "worse"):
            source = pair[role]["source"]
            path = ROOT / "browser" / frozen[entry["figure_id"]]["image"] if source.startswith("browser:") else ROOT / source
            assert path.exists(), "missing " + str(path)
            dest, digest = neutral_copy(path, convert=True)
            entry[role] = {"source": source if not source.startswith("browser:") else str(path.relative_to(ROOT)),
                           "source_sha256": sha(path), "image": str(dest), "image_sha256": digest}
        manifest["pairs"].append(entry)
    assert len(manifest["pairs"]) * 2 <= 24
    save(OUT / "calibration_manifest.json", manifest)
    jobs = make_jobs(inputs, "full")
    save(OUT / "plan.json", {
        "created_at": time.time(),
        "authorization": "Moritz (2026-11-29/30): apply the already-agreed visual-explanation rubric to the 50-row pilot. No model call until the ChatGPT quota resets (about 2026-12-02 19:04 ET).",
        "judge": {"provider": PROVIDER, "model": MODEL, "effort": EFFORT}, "image_only_plus_subject_facts": True,
        "protocol": str(PROTOCOL.relative_to(ROOT)), "protocol_sha256_at_prepare": sha(PROTOCOL) if PROTOCOL.exists() else None,
        "prompt_v1_sha256": sha(SYSTEM_V1), "facts_source": str(FACTS_PATH.relative_to(ROOT)),
        "defect_plan": str((DEFECT / "plan.json").relative_to(ROOT)), "defect_plan_sha256": sha(DEFECT / "plan.json"),
        "excluded": {"invalid_svg": sorted(invalid), "refusals": len(defect["skips"])},
        "inputs": inputs, "jobs": jobs, "call_count": len(jobs), "passes": list(PASSES),
        "calibration_calls_per_version": len(manifest["pairs"]) * 2 * len(PASSES), "max_parallel": PARALLEL,
        "paid_api_fallback": False, "automatic_retries": False, "call_timeout_s": CALL_TIMEOUT})
    save(OUT / "state.json", {"status": "prepared", "prompt_version": "v1", "revisions_used": 0, "frozen": None, "gate": None, "history": []})
    print(f"Frozen {len(inputs)} images, {len(jobs)} full calls, {len(manifest['pairs']) * 2 * len(PASSES)} calibration calls per prompt version")


def state():
    return load(OUT / "state.json")


def save_state(st, status, note=None):
    st["status"] = status
    st.setdefault("history", []).append({"at": time.time(), "status": status, "note": note})
    save(OUT / "state.json", st)


def quota_check():
    C.OUT = OUT
    try:
        C.quota(PROVIDER)
    except Exception as error:
        raise Blocked(str(error))


def job_folder(job, version):
    base = OUT / "calibration" / version / "jobs" if job["set"] == "calibration" else OUT / "jobs"
    return base / job["id"]


def archive_attempt(folder):
    names = ["receipt.json", "reply.txt", "reply.usage.json", "transport.stderr.txt", "prompt.txt", "system.txt"]
    present = [n for n in names if (folder / n).exists()]
    if not present:
        return
    n = len(list((folder / "attempts").glob("attempt_*"))) + 1 if (folder / "attempts").exists() else 1
    dest = folder / "attempts" / f"attempt_{n:03d}"
    dest.mkdir(parents=True)
    for name in present:
        shutil.move(str(folder / name), str(dest / name))


def invoke_model(job, folder):
    """One bounded subscription call through the wrapper. Returns (returncode, stderr, timed_out)."""
    cmd = [sys.executable, str(WRAPPER), "--provider", PROVIDER, "--model", MODEL, "--effort", EFFORT,
           "--prompt-file", str(folder / "prompt.txt"), "--system-prefix-file", str(folder / "system.txt"),
           "--out", str(folder / "reply.txt"), "--neutral-cwd", str(OUT / "neutral_cwd"), "--timeout", str(CALL_TIMEOUT),
           "--image", job["image"], "--fail-fast"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
    try:
        _, stderr = proc.communicate(timeout=CALL_TIMEOUT + 120)
        return proc.returncode, stderr, False
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGTERM)
        try:
            _, stderr = proc.communicate(timeout=15)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            _, stderr = proc.communicate()
        return -1, stderr, True


def one(job, version, facts):
    """Returns ok | skipped | reparsed | a failure string. Never retries inside the call."""
    if STOP.is_set():
        return "stopped"
    folder = job_folder(job, version)
    if (folder / "report.json").exists():
        return "skipped"
    if sha(Path(job["image"])) != job["image_sha256"]:
        return "image_hash_mismatch"
    receipt = load(folder / "receipt.json")
    if receipt and receipt.get("status") == "transport_ok" and (folder / "reply.txt").exists():
        try:
            save(folder / "report.json", parse((folder / "reply.txt").read_text()))
            receipt["status"] = "ok"
            save(folder / "receipt.json", receipt)
            return "reparsed"
        except Exception as error:
            receipt.update(status="invalid_json", error=str(error))
            save(folder / "receipt.json", receipt)
            return "invalid_json"
    if (folder / "attempts").exists() and len(list((folder / "attempts").glob("attempt_*"))) >= MAX_ATTEMPTS:
        return "needs_human_attempt_cap"
    quota_check()
    archive_attempt(folder)
    system_text = system_path(version).read_text()
    prompt_text = facts_prompt(facts[job["figure_id"]])
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "system.txt").write_text(system_text)
    (folder / "prompt.txt").write_text(prompt_text)
    receipt = {"status": "started", "job": job, "prompt_version": version, "system_sha256": sha(system_text),
               "prompt_sha256": sha(prompt_text), "at": time.time(), "paid_api_charge_usd": 0}
    save(folder / "receipt.json", receipt)
    code, stderr, timed_out = invoke_model(job, folder)
    (folder / "transport.stderr.txt").write_text(stderr or "")
    if timed_out:
        receipt.update(status="error", error="timeout")
        save(folder / "receipt.json", receipt)
        return "timeout"
    usage = load(folder / "reply.usage.json", {})
    receipt.update(usage=usage, exit_code=code, finished_at=time.time())
    models = usage.get("assistant_models") or []
    if code or not models or any(m != PROVIDER + "/" + MODEL for m in models) or not (folder / "reply.txt").exists():
        receipt.update(status="error", error=usage.get("error", (stderr or "")[-300:]))
        save(folder / "receipt.json", receipt)
        return "transport_error"
    receipt["status"] = "transport_ok"
    save(folder / "receipt.json", receipt)
    try:
        save(folder / "report.json", parse((folder / "reply.txt").read_text()))
    except Exception as error:
        receipt.update(status="invalid_json", error=str(error))
        save(folder / "receipt.json", receipt)
        return "invalid_json"
    receipt["status"] = "ok"
    save(folder / "receipt.json", receipt)
    return "ok"


GOOD = ("ok", "skipped", "reparsed")


def run_jobs(jobs, version, facts):
    """Canary first (the first job alone), then the rest with PARALLEL workers. First failure stops the run.
    Returns {"failures": [...], "blocked": str|None}."""
    failures, blocked = [], []
    STOP.clear()

    def task(job):
        if STOP.is_set():
            return
        try:
            result = one(job, version, facts)
        except Blocked as error:
            blocked.append(str(error))
            STOP.set()
            print(job["id"], "blocked", flush=True)
            return
        except Exception as error:
            result = "error: " + str(error)
        if result not in GOOD and result != "stopped":
            failures.append({"id": job["id"], "result": result})
            STOP.set()
        print(job["id"], result, flush=True)

    pending = [j for j in jobs if not (job_folder(j, version) / "report.json").exists()]
    if pending:
        task(pending[0])
        if not STOP.is_set():
            with ThreadPoolExecutor(PARALLEL) as pool:
                list(pool.map(task, pending[1:]))
    return {"failures": failures, "blocked": blocked[0] if blocked else None}


def load_reports(jobs, version):
    out = {}
    for job in jobs:
        report = load(job_folder(job, version) / "report.json")
        if report:
            out.setdefault(job["key"], {})[job["pass"]] = report
    return out


def evaluate_gate(manifest, version):
    jobs = calibration_jobs(manifest)
    reports = load_reports(jobs, version)
    rules = manifest["gate_rules"]
    missing = [j["id"] for j in jobs if j["pass"] not in reports.get(j["key"], {})]
    if missing:
        return {"status": "not_run", "version": version, "details": f"{len(missing)} calibration reports missing", "pairs": []}
    by_figure = {}
    for key, passes in reports.items():
        fig = next(i["figure_id"] for i in calibration_images(manifest) if i["key"] == key)
        by_figure.setdefault(fig, []).extend(passes.values())
    rows, gating_margins = [], []
    for pair in manifest["pairs"]:
        applicable = applicable_checks(by_figure[pair["figure_id"]])
        better = score_group(reports[pair["id"] + "_better"], applicable)
        worse = score_group(reports[pair["id"] + "_worse"], applicable)
        margin = better["mean_score"] - worse["mean_score"]
        pass_diffs = [b - w for b, w in zip(better["pass_scores"], worse["pass_scores"])]
        need = {"strict": rules["strict_margin"], "supporting": rules["supporting_margin"]}.get(pair["tier"])
        reproduced = None if need is None else (margin >= need - 1e-12 and (pair["tier"] != "strict" or all(d > 0 for d in pass_diffs)))
        if pair["tier"] in ("strict", "supporting"):
            gating_margins.append(margin)
        rows.append({"pair": pair["id"], "tier": pair["tier"], "better_mean": better["mean_score"], "worse_mean": worse["mean_score"],
                     "margin": margin, "pass_diffs": pass_diffs, "reproduced": reproduced,
                     "applicable_checks": sorted(applicable),
                     "better_criteria": better["criteria_means"], "worse_criteria": worse["criteria_means"]})
    strict = [r for r in rows if r["tier"] == "strict"]
    support = [r for r in rows if r["tier"] == "supporting"]
    strict_ok = all(r["reproduced"] for r in strict)
    support_n = sum(bool(r["reproduced"]) for r in support)
    mean_margin = sum(gating_margins) / len(gating_margins)
    passed = strict_ok and support_n >= rules["supporting_required_min"] and mean_margin >= rules["mean_margin_all_gating"] - 1e-12
    details = (f"{version}: strict {sum(bool(r['reproduced']) for r in strict)}/{len(strict)}, supporting {support_n}/{len(support)}, "
               f"mean margin {mean_margin:.3f} (needs strict all, supporting >={rules['supporting_required_min']}, mean margin >={rules['mean_margin_all_gating']})")
    return {"status": "passed" if passed else "failed", "version": version, "details": details, "mean_margin": mean_margin, "pairs": rows}


def calibration_jobs(manifest):
    inputs = {img["key"]: {"figure_id": img["figure_id"], "image": img["image"], "image_sha256": img["image_sha256"]}
              for img in calibration_images(manifest)}
    return make_jobs(inputs, "calibration")


def revise(prompt_file, reason):
    st = state()
    if st["status"] != "gate_failed_needs_revision" or st["revisions_used"] != 0:
        raise SystemExit("A revision is allowed only once, right after the first failed gate. Status: " + st["status"])
    if len(reason.strip()) < 20:
        raise SystemExit("Give a real reason (at least 20 characters).")
    new = Path(prompt_file).read_text()
    old = system_path("v1").read_text()
    if new == old:
        raise SystemExit("The revised prompt is identical to v1.")
    system_path("v2").write_text(new)
    diff = "".join(difflib.unified_diff(old.splitlines(True), new.splitlines(True), "v1.system.txt", "v2.system.txt"))
    save(OUT / "prompt_revision.json", {"at": time.time(), "reason": reason, "v1_sha256": sha(old), "v2_sha256": sha(new), "diff": diff,
                                       "gate_v1": load(OUT / "calibration/v1/gate.json")})
    st["prompt_version"], st["revisions_used"] = "v2", 1
    save_state(st, "calibrating", "revision v2 recorded; rerun calibration")
    print("Recorded v2. Run: run")


def run():
    plan = load(OUT / "plan.json")
    st = state()
    manifest = load(OUT / "calibration_manifest.json")
    facts = json.loads(FACTS_PATH.read_text())
    if not plan or not st:
        raise SystemExit("Run prepare first.")
    if st["status"] in ("gate_failed_final", "gate_failed_needs_revision"):
        print("Gate failed:", (st.get("gate") or {}).get("details"))
        print("Final. Stop and report." if st["status"] == "gate_failed_final" else "One revision allowed: revise --prompt-file F --reason '...'")
        summarize()
        return 4
    if st["status"] == "complete":
        summarize()
        print("Already complete")
        return 0
    if not st.get("frozen"):
        version = st["prompt_version"]
        assert sha(system_path(version).read_text()) == (plan["prompt_v1_sha256"] if version == "v1" else load(OUT / "prompt_revision.json")["v2_sha256"]), "prompt file changed"
        save_state(st, "calibrating", version)
        outcome = run_jobs(calibration_jobs(manifest), version, facts)
        if outcome["failures"] or outcome["blocked"]:
            save_state(st, "blocked_quota" if outcome["blocked"] else "stopped_failure", outcome["blocked"] or outcome["failures"])
            save(OUT / "run_failures.json", outcome)
            summarize()
            return 3
        gate = evaluate_gate(manifest, version)
        save(OUT / "calibration" / version / "gate.json", gate)
        st["gate"] = {"status": gate["status"], "details": gate["details"], "version": version}
        if gate["status"] != "passed":
            save_state(st, "gate_failed_needs_revision" if st["revisions_used"] == 0 else "gate_failed_final", gate["details"])
            summarize()
            print("Gate failed:", gate["details"])
            return 4
        st["frozen"] = {"prompt_version": version, "system_sha256": sha(system_path(version).read_text()), "at": time.time()}
        save(OUT / "frozen.json", st["frozen"])
        save_state(st, "frozen", gate["details"])
    frozen = st["frozen"]
    assert sha(system_path(frozen["prompt_version"]).read_text()) == frozen["system_sha256"], "frozen prompt changed"
    save_state(st, "full_running", frozen["prompt_version"])
    outcome = run_jobs(plan["jobs"], frozen["prompt_version"], facts)
    save(OUT / "run_failures.json", outcome)
    if outcome["failures"] or outcome["blocked"]:
        save_state(st, "blocked_quota" if outcome["blocked"] else "stopped_failure", outcome["blocked"] or outcome["failures"])
        summarize()
        return 3
    save_state(st, "complete", None)
    summarize()
    return 0


def frozen_version():
    return ((state() or {}).get("frozen") or {}).get("prompt_version", "v1")


def score_full(plan):
    reports = load_reports(plan["jobs"], frozen_version())
    by_figure = {}
    for key, passes in reports.items():
        by_figure.setdefault(plan["inputs"][key]["figure_id"], []).extend(passes.values())
    drawings = {}
    for key, passes in reports.items():
        meta = plan["inputs"][key]
        scored = score_group(passes, applicable_checks(by_figure[meta["figure_id"]]))
        if scored:
            drawings[key] = {"candidate": meta["candidate"], "figure_id": meta["figure_id"], "pass_scores": scored["pass_scores"],
                             "mean_score": scored["mean_score"], "criteria_means": scored["criteria_means"], "uncertain_checks": scored["uncertain_checks"]}
    return reports, drawings


def gate_block(st):
    gate = (st or {}).get("gate")
    if not gate:
        return {"status": "not_run", "details": "no calibration gate has completed"}
    status = "passed" if gate["status"] == "passed" else "failed" if gate["status"] == "failed" else "not_run"
    return {"status": status, "details": gate["details"]}


def summarize():
    plan, st = load(OUT / "plan.json"), state()
    if not plan:
        raise SystemExit("Run prepare first.")
    reports, drawings = score_full(plan)
    gate = gate_block(st)
    if gate["status"] != "passed":
        drawings = {}
    save(OUT / "scores.json", {"protocol_sha256": sha(PROTOCOL) if PROTOCOL.exists() else None, "gate": gate, "drawings": drawings})
    models = {}
    for key, d in drawings.items():
        m = models.setdefault(d["candidate"], {"n": 0, "mean_visual_explanation": 0.0, "ratings": {k: {"no": 0, "partly": 0, "yes": 0} for k in CHECKS}})
        m["n"] += 1
        m["mean_visual_explanation"] += d["mean_score"]
        for p in reports[key].values():
            for k in CHECKS:
                m["ratings"][k][p["criteria"][k]["rating"]] += 1
    for m in models.values():
        m["mean_visual_explanation"] /= m["n"]
    save(OUT / "summary.json", {
        "status": (st or {}).get("status"), "gate": gate, "calls_planned": plan["call_count"],
        "reports_saved": sum(len(p) for p in reports.values()), "drawings_scored": len(drawings),
        "protocol_sha256_at_prepare": plan.get("protocol_sha256_at_prepare"), "protocol_sha256_now": sha(PROTOCOL) if PROTOCOL.exists() else None,
        "per_candidate": models,
        "note": "Visual-explanation only. No combined score. Candidates are not ranked here. Not independent validation."})
    print("reports", sum(len(p) for p in reports.values()), "of", plan["call_count"], "| scored drawings", len(drawings), "| gate", gate["status"], flush=True)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["prepare", "run", "revise", "summarize", "status"])
    ap.add_argument("--prompt-file")
    ap.add_argument("--reason")
    args = ap.parse_args(argv)
    C.OUT = OUT
    if args.command == "prepare":
        return prepare()
    if args.command == "run":
        return run()
    if args.command == "revise":
        return revise(args.prompt_file, args.reason or "")
    if args.command == "summarize":
        return summarize()
    print(json.dumps(state(), indent=2))


if __name__ == "__main__":
    code = main()
    raise SystemExit(code or 0)
