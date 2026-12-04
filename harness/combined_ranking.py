#!/usr/bin/env python3
"""Combined ranking from saved scores, following
research/scoring/combined-ranking-preregistration-nov30.md. No model calls."""
import itertools
import json
import math
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "runs/defect_pilot50_v1"
VISUAL = ROOT / "runs/visual_explain_pilot50_v1/scores.json"
OUT = ROOT / "runs/combined_ranking_pilot50_v1"
MODELS = ["openai__gpt-6.1-sol", "openai__gpt-6.2-astra", "openai__gpt-6.2-sol", "openai__gpt-6-luna",
          "anthropic__claude-fable-5-2", "anthropic__claude-opus-5-5", "anthropic__claude-sonnet-5-5", "anthropic__claude-haiku-5-5"]
BASELINE = "original"
DIMS = ["content", "visual", "drawing"]
M_PRIMARY = 3


def load(path):
    return json.loads(Path(path).read_text())


def drawing_risk(report_pair, m):
    """R per the preregistration: mean over broad passes of (minor + m*major affected) / (labels + connectors), capped at 1."""
    values = []
    for key in ("broad1", "broad2"):
        r = report_pair.get(key)
        if not r:
            return None
        n = r["labels"] + r["connectors"]
        if n <= 0:
            return None
        a = r["affected"]
        minor = a["labels"]["minor"] + a["connectors"]["minor"]
        major = a["labels"]["major"] + a["connectors"]["major"]
        values.append(min(1.0, (minor + m * major) / n))
    return sum(values) / len(values)


def build_rows(m=M_PRIMARY):
    plan = load(PILOT / "plan.json")
    summary = load(PILOT / "summary.json")["drawings"]
    joint = {d["drawing_id"]: d for d in load(PILOT / "joint_content_visual.json")["drawings"]}
    visual = load(VISUAL)["drawings"] if VISUAL.exists() else {}
    rows = {}
    for did, meta in plan["inputs"].items():
        cand = meta["candidate"]
        j = joint[did]
        rows[(cand, meta["figure_id"])] = {
            "drawing_id": did,
            "content": None if j.get("invalid_svg") else j["content_pct"],
            "drawing": None if j.get("invalid_svg") else (None if (R := drawing_risk(summary[did]["reports"], m)) is None else 100 * (1 - R)),
            "visual": (visual[did]["mean_score"] * 100) if did in visual else None,
            "invalid_svg": bool(j.get("invalid_svg")),
            "matched42": bool(j.get("matched42")),
            "sensitivity41": bool(j.get("sensitivity41")),
        }
    for s in plan["skips"]:
        rows[(s["candidate"], s["figure_id"])] = {"drawing_id": None, "content": None, "drawing": None, "visual": None, "refused": True, "invalid_svg": False, "matched42": False, "sensitivity41": False}
    return rows, plan


def tasks(plan):
    return list(plan["sample"]["ids"])


def dim_means(rows, cands, task_ids, failure_zero=False, dims=DIMS):
    out = {}
    for c in cands:
        per = {d: [] for d in dims}
        for t in task_ids:
            r = rows.get((c, t))
            failed = r is None or r.get("refused") or r.get("invalid_svg")
            for d in dims:
                if failed and failure_zero:
                    per[d].append(0.0)
                elif not failed and r[d] is not None:
                    per[d].append(r[d])
        out[c] = {d: (sum(v) / len(v) if v else None) for d, v in per.items()}
        out[c]["n"] = {d: len(per[d]) for d in dims}
    return out


def combine(scores, weights=(1 / 3, 1 / 3, 1 / 3), geometric=False, dims=DIMS):
    if any(scores[d] is None for d in dims):
        return None
    if geometric:
        if any(scores[d] <= 0 for d in dims):
            return 0.0
        return math.exp(sum(w * math.log(scores[d]) for w, d in zip(weights, dims)))
    return sum(w * scores[d] for w, d in zip(weights, dims))


def rank(values):
    ordered = sorted([k for k, v in values.items() if v is not None], key=lambda k: -values[k])
    return {k: i + 1 for i, k in enumerate(ordered)}


def analysis_for(rows, task_ids, dims, m_label, failure_zero=False):
    means = dim_means(rows, MODELS, task_ids, failure_zero, dims)
    combined = {c: combine(means[c], dims=dims, weights=tuple(1 / len(dims) for _ in dims)) for c in MODELS}
    return means, combined, rank(combined)


def weight_grid(means, dims, step=10):
    wins = {c: 0 for c in MODELS}
    ranks = {c: [] for c in MODELS}
    total = 0
    for w in itertools.product(range(0, 101, step), repeat=len(dims) - 1):
        last = 100 - sum(w)
        if last < 0:
            continue
        weights = tuple(x / 100 for x in (*w, last))
        comb = {c: combine(means[c], weights, dims=dims) for c in MODELS}
        r = rank(comb)
        total += 1
        for c in MODELS:
            if c in r:
                ranks[c].append(r[c])
                wins[c] += r[c] == 1
    return {c: {"first_share": wins[c] / total if total else None, "rank_min": min(ranks[c]) if ranks[c] else None, "rank_max": max(ranks[c]) if ranks[c] else None} for c in MODELS}, total


def bootstrap(rows, task_ids, dims, n=2000, seed=20261130):
    rng = random.Random(seed)
    freq = {c: {i: 0 for i in range(1, len(MODELS) + 1)} for c in MODELS}
    for _ in range(n):
        sample = [rng.choice(task_ids) for _ in task_ids]
        means = dim_means(rows, MODELS, sample, False, dims)
        comb = {c: combine(means[c], dims=dims, weights=tuple(1 / len(dims) for _ in dims)) for c in MODELS}
        for c, k in rank(comb).items():
            freq[c][k] += 1
    return {c: {"rank_share": {k: v / n for k, v in freq[c].items()}, "first_share": freq[c][1] / n} for c in MODELS}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows, plan = build_rows()
    all_tasks = tasks(plan)
    m42 = [t for t in all_tasks if all(rows.get((c, t)) and rows[(c, t)]["matched42"] for c in MODELS)]
    s41 = [t for t in m42 if all(rows[(c, t)]["sensitivity41"] for c in MODELS)]
    visual_ready = all(rows[(c, t)]["visual"] is not None for c in MODELS for t in m42)
    dims = DIMS if visual_ready else ["content", "drawing"]
    result = {
        "preregistration": "research/scoring/combined-ranking-preregistration-nov30.md",
        "status": "complete" if visual_ready else "partial_visual_explanation_missing",
        "dimensions_in_primary": dims,
        "note": "Primary combined score is the equal-weight arithmetic mean of the listed dimensions on the same successfully rendered tasks." + ("" if visual_ready else " Without visual explanation, this is only a two-rubric preview and not the declared three-rubric ranking."),
        "tasks": {"matched": len(m42), "sensitivity41": len(s41)},
        "models": MODELS,
    }
    means, combined, ranks = analysis_for(rows, m42, dims, "primary")
    result["primary"] = {"means": means, "combined": combined, "rank": ranks}
    baseline = dim_means(rows, [BASELINE], m42, False, dims)[BASELINE]
    result["baseline_original"] = baseline
    sens = {}
    for key, ids, fz in [("failure_zero_all50", all_tasks, True), ("exclude_flagged_source41", s41, False)]:
        mm, cc, rr = analysis_for(rows, ids, dims, key, fz)
        sens[key] = {"tasks": len(ids), "means": mm, "combined": cc, "rank": rr, "baseline": dim_means(rows, [BASELINE], ids, fz, dims)[BASELINE]}
    for m in (1, 2, 5):
        r2, _ = build_rows(m)
        mm, cc, rr = analysis_for(r2, m42, dims, "m%d" % m)
        sens["drawing_multiplier_%d" % m] = {"means": mm, "combined": cc, "rank": rr, "baseline": dim_means(r2, [BASELINE], m42, False, dims)[BASELINE]}
    geo = {c: combine(means[c], dims=dims, weights=tuple(1 / len(dims) for _ in dims), geometric=True) for c in MODELS}
    sens["geometric_mean"] = {"combined": geo, "rank": rank(geo)}
    dim_ranks = {d: rank({c: means[c][d] for c in MODELS}) for d in dims}
    mean_rank = {c: sum(dim_ranks[d][c] for d in dims) / len(dims) for c in MODELS if all(c in dim_ranks[d] for d in dims)}
    sens["mean_of_dimension_ranks"] = {"dimension_ranks": dim_ranks, "mean_rank": mean_rank, "rank": rank({c: -v for c, v in mean_rank.items()})}
    grid, count = weight_grid(means, dims)
    sens["weight_grid"] = {"combinations": count, "models": grid}
    sens["bootstrap_tasks"] = bootstrap(rows, m42, dims)
    result["sensitivity"] = sens
    cost = load(PILOT / "generation_cost_analysis.json")["cohorts"]["matched42"]["models"]
    result["api_equivalent_generation_cost_usd_per_image"] = {c: cost[c]["mean_usd"] for c in MODELS}
    result["output_validity"] = {c: load(PILOT / "joint_content_visual.json")["full50"]["models"][c] for c in MODELS}
    (OUT / "combined_ranking.json").write_text(json.dumps(result, indent=2))
    print(json.dumps({"status": result["status"], "dims": dims, "rank": ranks, "combined": {c: round(v, 2) for c, v in combined.items()}}, indent=2))


if __name__ == "__main__":
    main()
