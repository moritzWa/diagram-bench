#!/usr/bin/env python3
"""Collect the score files into viewer/results.js (window.RESULTS = {...};) and viewer/results.json. Standard library only.

usage: export_results.py [--track A]
Schema: generated_at; rows [{id, title, field, arxiv_id, license, original_png}]; models [{id, provider, label, is_original}];
samples [{row, model, track, sample, png_path, format_status, flawless_pass, graded_score, comprehension_score,
flaws [{type, severity, description, evidence, judges}]}]. Paths are relative to viewer/. Only counted (consensus) flaws are exported.
A model or row without scored samples is simply absent from `samples`.
"""
import argparse, datetime, json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate import MODELS
from score import ROOT, SEV_RANK

ORIGINAL = "original"


def short(s, n=220):
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[:n - 1].rstrip() + "…"


def export_flaw(f):
    return {"type": f["type"], "severity": f["severity"], "description": short(f.get("explanation")),
            "evidence": short(f.get("image_quote"), 160), "judges": f.get("judges") or []}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--track", default="A")
    a = ap.parse_args()
    index = json.load(open(ROOT / "rows/index.json"))["rows"]
    rows = [{"id": r["row_id"], "title": r["title"], "field": r["field"], "arxiv_id": r["arxiv_id"], "license": r["license"],
             "original_png": "../" + r["paths"]["figure"]} for r in index if r["complexity"].get("headline_eligible", True)]
    models = [{"id": ORIGINAL, "provider": "Paper", "label": "Original figure (paper)", "is_original": True}]
    models += [{"id": mid, "provider": provider, "label": mid, "is_original": False} for mid, (_, provider) in MODELS.items()]
    known_rows, known_models = {r["id"] for r in rows}, {m["id"] for m in models}
    samples = []
    for p in sorted((ROOT / "runs" / a.track).glob("*/*/s*.score.json")):
        s = json.load(open(p))
        if s["row"] not in known_rows or s["model"] not in known_models:
            continue
        png = p.with_name(re.sub(r"\.score\.json$", ".png", p.name))
        flaws = sorted(s.get("flaws") or [], key=lambda f: -SEV_RANK[f["severity"]])
        samples.append({"row": s["row"], "model": s["model"], "track": s["track"], "sample": s["sample"],
                        "png_path": "../" + str(png.relative_to(ROOT)) if png.exists() else None,
                        "format_status": s["format_status"], "status": s.get("status"), "fail_reason": s.get("fail_reason"), "flawless_pass": s["flawless_pass"], "graded_score": s["graded_score"],
                        "comprehension_score": s["comprehension_score"], "flaws": [export_flaw(f) for f in flaws]})
    res = {"generated_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "rows": rows, "models": models, "samples": samples}
    out = ROOT / "viewer"
    (out / "results.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    (out / "results.js").write_text("window.RESULTS = " + json.dumps(res, ensure_ascii=False).replace("</", "<\\/") + ";\n")
    print(f"{len(rows)} rows, {len(models)} models, {len(samples)} samples -> viewer/results.js, viewer/results.json")


if __name__ == "__main__":
    main()
