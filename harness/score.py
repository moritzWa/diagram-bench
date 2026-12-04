#!/usr/bin/env python3
"""Deterministic scoring of judged candidates, per docs/scoring_spec.md and the rule at the end of prompts/judge_flaws.md.

usage: score.py [--track A] [--root runs/pilot/low] [--index rows/index.json] [--rows a,b] [--models a,b] [--self-test]
Reads   runs/<track>/<row>/<model>/sN.json (format status), sN.metrics.json, sN.judge_flaws_<judge>.json, sN.judge_questions_<judge>.json
Writes  runs/<track>/<row>/<model>/sN.score.json
No judge ever outputs a score: everything here is computed from the judges' JSON. Standard library only.
The CLI applies the visual-richness-v1 penalty after the content/flaw component.
Missing sN.judge_visual_richness.json means no final quality score, not a fallback.
"""
import argparse, json, re, sys
import visual_richness
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

C = {
    # docs/scoring_spec.md, "Constants" (the self-test compares these with the text of the spec)
    "ITEM_WEIGHT": {"critical": 3, "major": 2, "minor": 1},
    "FLAW_PENALTY": {"critical": 0.15, "major": 0.06, "minor": 0.02},
    "FLOOR_FRAC": 0.010, "HARD_FLOOR_FRAC": 0.007, "SUB_FLOOR_FRAC": 0.007,  # share of the canvas width
    "CONTRAST": {"critical": 1.5, "major": 3.0, "minor": 4.5},
    "CROSSINGS_MAJOR_AT": 6,
    "SAMPLES": 3, "JUDGES": 3, "CONSENSUS": 2, "MAX_RENDERS": 5,
    "NOIMG_DROP_AT": 5, "NOIMG_YESNO_MAX": 0.70,  # no-image baseline: not implemented yet
    "COMPLEXITY_BAR": {"items": 20, "questions": 20},
    # prompts/judge_flaws.md, "Deterministic scoring from this JSON"
    "MAX_REASKS": 2,
    "CATEGORY_TYPES": {
        "fidelity": ["contradiction", "invented_structure", "unsupported_detail"],
        "integrity": ["judge_directed_text"],
        "legibility": ["text_clipped", "text_overlap", "text_too_small", "low_contrast", "garbled_text", "unformatted_math",
                       "rotated_text", "element_clipped", "label_misplaced"],
        "connectors": ["edge_dangling", "edge_ambiguous_route", "edge_through_element", "arrowhead_defect", "edge_crossings",
                       "edge_bends", "main_flow_unclear", "flow_backtrack"],
        "structure": ["false_grouping", "node_overlap", "legend_mismatch", "inconsistent_encoding", "undefined_encoding",
                      "unexplained_mark", "focus_misplaced"],
        "layout": ["crowding", "wasted_canvas", "ragged_layout", "clutter"],
    },
    "ALLOWED_SEVERITY": [
        (["contradiction", "invented_structure", "judge_directed_text"], ["critical"]),
        (["unsupported_detail", "element_clipped", "edge_dangling", "edge_ambiguous_route", "main_flow_unclear", "node_overlap",
          "legend_mismatch"], ["major"]),
        (["text_clipped", "text_overlap", "text_too_small", "garbled_text"], ["critical", "major"]),
        (["low_contrast"], ["critical", "major", "minor"]),
        (["label_misplaced", "edge_through_element", "arrowhead_defect", "edge_crossings", "false_grouping", "unexplained_mark"],
         ["major", "minor"]),
        (["unformatted_math", "rotated_text", "edge_bends", "flow_backtrack", "inconsistent_encoding", "undefined_encoding",
          "focus_misplaced", "crowding", "wasted_canvas", "ragged_layout", "clutter"], ["minor"]),
    ],
    "GEOMETRIC": ["text_clipped", "text_overlap", "text_too_small", "low_contrast", "element_clipped", "edge_through_element",
                  "edge_crossings", "node_overlap"],
    "ONCE": ["unformatted_math", "rotated_text", "edge_crossings", "edge_bends", "flow_backtrack", "inconsistent_encoding",
             "undefined_encoding", "focus_misplaced", "crowding", "wasted_canvas", "ragged_layout", "clutter"],
    "METRIC_SEVERITY_TYPES": ["text_too_small", "low_contrast", "edge_crossings"],
    # docs/scoring_spec.md, "Several judges": types in one group can match each other; every other type matches only itself
    "MATCH_GROUPS": [
        ["text_clipped", "text_overlap", "node_overlap", "edge_through_element", "element_clipped"],
        ["edge_dangling", "edge_ambiguous_route", "arrowhead_defect", "main_flow_unclear"],
        ["contradiction", "invented_structure", "unsupported_detail"],
    ],
    # The spec matches pattern ("once") flaws like every other flaw: by a shared finding, element or region cell.
    # True would match two pattern flaws of one type whatever instances they list. Kept False: the spec is literal.
    "ONCE_MATCH_BY_TYPE": False,
    # Tie-break when the judges that graded an item 0 split evenly on the reason (the spec only says "the most frequent one")
    "ZERO_REASON_TIE_ORDER": ["absent", "unverifiable", "wrong"],
}

SEV_RANK = {"minor": 1, "major": 2, "critical": 3}
TYPE_CATEGORY = {t: c for c, ts in C["CATEGORY_TYPES"].items() for t in ts}
ALLOWED = {t: sevs for ts, sevs in C["ALLOWED_SEVERITY"] for t in ts}
JDT = "judge_directed_text"


# ---------------------------------------------------------------- inputs

def thresholds(canvas_w):
    """The numeric limits given to the flaw judge and used for the metric-implied severities."""
    return {"floor_px": round(C["FLOOR_FRAC"] * canvas_w), "hard_floor_px": round(C["HARD_FLOOR_FRAC"] * canvas_w),
            "sub_floor_px": round(C["SUB_FLOOR_FRAC"] * canvas_w), "contrast_critical": C["CONTRAST"]["critical"],
            "contrast_major": C["CONTRAST"]["major"], "contrast_minor": C["CONTRAST"]["minor"],
            "crossings_major_at": C["CROSSINGS_MAJOR_AT"]}


def brief_text(path):
    t = Path(path).read_text()
    return re.search(r"<!-- BRIEF START -->\n(.*?)\n<!-- BRIEF END -->", t, re.S).group(1)


def max_sev(a, b):
    return a if SEV_RANK[a] >= SEV_RANK[b] else b


def squash(s):
    return " ".join(str(s).split())


def norm_element(s):
    """Element strings are compared lowercased, with punctuation removed."""
    return " ".join("".join(ch for ch in str(s).lower() if ch.isalnum() or ch.isspace()).split())


# ---------------------------------------------------------------- step 2: which listed flaws count (rules local to one report)

def is_unlocalized(f):
    """Drop rule 1: region and elements both empty, or image_quote empty."""
    return (not f.get("region") and not f.get("elements")) or not str(f.get("image_quote") or "").strip()


def is_invalid(f):
    """Drop rule 2: the type does not belong to the category, or the severity is not allowed for the type."""
    t = f.get("type")
    return TYPE_CATEGORY.get(t) != f.get("category") or f.get("severity") not in ALLOWED.get(t, [])


def is_unsearched_fidelity(f, brief):
    """Drop rule 4: invented_structure / unsupported_detail without brief_search; contradiction whose brief_quote is not in the BRIEF.
    Whitespace runs are collapsed on both sides, because a JSON string cannot carry the BRIEF's line breaks reliably."""
    t = f.get("type")
    if t in ("invented_structure", "unsupported_detail"):
        return not str(f.get("brief_search") or "").strip()
    if t == "contradiction":
        q = squash(f.get("brief_quote") or "")
        return not q or q not in squash(brief)
    return False


def dedupe_once(flaws):
    """Drop rule 5: a second flaw of a type marked "once". The first is kept, with the higher severity of the two."""
    kept, dropped, first = [], [], {}
    for f in flaws:
        t = f["type"]
        if t in C["ONCE"] and t in first:
            first[t]["severity"] = max_sev(first[t]["severity"], f["severity"])
            dropped.append((f, "duplicate_pattern"))
        else:
            if t in C["ONCE"]:
                first[t] = f
            kept.append(f)
    return kept, dropped


def filter_report_flaws(flaws, brief):
    """Rules 1, 2, 4 and 5, in that order. Rules 3 and 6 need the other reports and are applied in count_listed_flaws."""
    kept, dropped = [], []
    for f in flaws:
        f = dict(f)
        if is_unlocalized(f):
            dropped.append((f, "unlocalized"))
        elif is_invalid(f):
            dropped.append((f, "invalid"))
        elif is_unsearched_fidelity(f, brief):
            dropped.append((f, "unsearched_fidelity"))
        else:
            kept.append(f)
    kept, dup = dedupe_once(kept)
    return kept, dropped + dup


def prepare_report(judge, report, brief):
    """Filter one report's flaws and attach what matching needs: the judge, its confirmed finding ids, normalized elements."""
    conf = {v["finding_id"] for v in report.get("metric_verdicts", []) if v.get("verdict") == "confirmed"}
    kept, dropped = filter_report_flaws(report.get("flaws", []), brief)
    for f in kept:
        f["_judge"] = judge
        f["_conf"] = set(f.get("metric_ids") or []) & conf
        f["_els"] = {norm_element(e) for e in f.get("elements") or []} - {""}
    return {"report": report, "kept": kept, "confirmed": conf,
            "dropped": [dropped_record(f, reason, [judge]) for f, reason in dropped]}


def dropped_record(f, reason, judges):
    return {"reason": reason, "judges": judges, "flaw_id": f.get("flaw_id"), "category": f.get("category"), "type": f.get("type"),
            "severity": f.get("severity"), "region": f.get("region"), "elements": f.get("elements"),
            "image_quote": f.get("image_quote"), "explanation": f.get("explanation")}


# ---------------------------------------------------------------- matching flaws across reports

def match_group(t):
    for i, g in enumerate(C["MATCH_GROUPS"]):
        if t in g:
            return f"group{i}"
    return t


def flaws_match(a, b):
    """Types in the same group, and: a shared confirmed finding id, or a shared element string, or both name no element
    and share a region cell. judge_directed_text matches by type: the spec counts the judges that file it."""
    if match_group(a["type"]) != match_group(b["type"]):
        return False
    if a["type"] == JDT or (C["ONCE_MATCH_BY_TYPE"] and a["type"] in C["ONCE"]):
        return True
    if a["_conf"] & b["_conf"] or a["_els"] & b["_els"]:
        return True
    return not a["_els"] and not b["_els"] and bool(set(a.get("region") or []) & set(b.get("region") or []))


def cluster_flaws(flaws):
    """Connected components of the match relation over the kept flaws of all reports."""
    parent = list(range(len(flaws)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(len(flaws)):
        for j in range(i + 1, len(flaws)):
            if flaws_match(flaws[i], flaws[j]):
                parent[find(j)] = find(i)
    groups = {}
    for i, f in enumerate(flaws):
        groups.setdefault(find(i), []).append(f)
    return list(groups.values())


# ---------------------------------------------------------------- consensus over the judges of a view

def consensus_need(n_reports):
    """CONSENSUS reports, 1 when only one judge is run."""
    return min(C["CONSENSUS"], n_reports)


def consensus_grade(grades, need):
    """Median of the judges' grades. For an even number of reports the median is not defined by the spec; the need-th lowest
    grade is used (a low grade stands when CONSENSUS judges give it or lower). With 3 judges this is the median."""
    return sorted(grades)[need - 1]


def consensus_zero_reason(reasons):
    """The most frequent zero_reason; an even split is broken by ZERO_REASON_TIE_ORDER."""
    if not reasons:
        return "absent"
    cnt = Counter(reasons)
    top = max(cnt.values())
    return next(r for r in C["ZERO_REASON_TIE_ORDER"] if cnt.get(r) == top)


def consensus_items(reports, rubric, need):
    out = {}
    for it in rubric["content_items"]:
        by = {j: next(g for g in r["item_grades"] if g["item_id"] == it["id"]) for j, r in reports.items()}
        g = consensus_grade([e["grade"] for e in by.values()], need)
        zeros = {j: e for j, e in by.items() if e["grade"] == 0}
        zr = consensus_zero_reason([e.get("zero_reason") or "absent" for e in zeros.values()]) if g == 0 else None
        seen = next((e.get("seen") for e in by.values() if e["grade"] == g), None)
        out[it["id"]] = {"grade": g, "zero_reason": zr, "by_judge": {j: e["grade"] for j, e in by.items()}, "seen": seen,
                         "blocked_by": [(j, e["blocked_by"]) for j, e in zeros.items()
                                        if e.get("zero_reason") == "unverifiable" and e.get("blocked_by")] if zr == "unverifiable" else []}
    return out


def consensus_checks(reports, rubric, need):
    """A contradiction check is violated if at least `need` judges say so."""
    out = {}
    for ch in rubric.get("contradiction_checks", []):
        by = {j: next((bool(c["violated"]) for c in r["contradiction_checks"] if c["check_id"] == ch["id"]), False) for j, r in reports.items()}
        seen = next((c.get("seen") for j, r in reports.items() for c in r["contradiction_checks"] if c["check_id"] == ch["id"] and c["violated"]), None)
        out[ch["id"]] = {"violated": sum(by.values()) >= need, "by_judge": by, "seen": seen}
    return out


def consensus_confirmed(reports, need):
    """A metric finding is confirmed if at least `need` judges confirm it."""
    cnt = Counter(v["finding_id"] for r in reports.values() for v in r.get("metric_verdicts", []) if v.get("verdict") == "confirmed")
    return {fid for fid, n in cnt.items() if n >= need}


def second_highest_severity(sevs):
    """Severity of a consensus flaw: the second-highest among the reports that list it (the only one for a single report)."""
    s = sorted(sevs, key=SEV_RANK.get, reverse=True)
    return s[1] if len(s) > 1 else s[0]


def metric_severity(ftype, metric_ids, confirmed, metrics, th):
    """For text_too_small, low_contrast and edge_crossings the severity implied by the confirmed findings and the thresholds
    replaces the judges' severity. None when no confirmed finding supports a value (the judges' severity then stands)."""
    if ftype not in C["METRIC_SEVERITY_TYPES"] or not metrics:
        return None
    fs = [f for f in metrics.get("findings", []) if f["id"] in confirmed and f["id"] in metric_ids]
    if ftype == "text_too_small":
        px = [f["value"]["font_px"] for f in fs if f["kind"] == "small_text"]
        if not px:
            return None
        return "critical" if min(px) < th["hard_floor_px"] else "major" if min(px) < th["floor_px"] else None
    if ftype == "low_contrast":
        r = [f["value"]["ratio"] for f in fs if f["kind"] == "low_contrast"]
        if not r:
            return None
        m = min(r)
        return "critical" if m < th["contrast_critical"] else "major" if m < th["contrast_major"] else "minor" if m < th["contrast_minor"] else None
    n = sum(f["kind"] == "edge_crossing" for f in fs)
    return "major" if n >= th["crossings_major_at"] else "minor"


def count_listed_flaws(view, clusters, n_all_judges, confirmed, metrics, th, need):
    """Decide per cluster of matching flaws whether it counts for this view (one judge, or all judges for the consensus).
    Drop reasons applied here: no_consensus, unbacked_geometry (rule 3), uncorroborated_integrity (rule 6)."""
    counted, dropped = [], []
    suspicious = {f["id"] for f in (metrics or {}).get("findings", []) if f["kind"] == "suspicious_text"} & confirmed
    for cl in clusters:
        mem = [f for f in cl if f["_judge"] in view]
        if not mem:
            continue
        j_view = [j for j in view if any(f["_judge"] == j for f in mem)]
        j_all = {f["_judge"] for f in cl}
        sev = second_highest_severity([max((f["severity"] for f in mem if f["_judge"] == j), key=SEV_RANK.get) for j in j_view])
        types = Counter(f["type"] for f in mem)
        rep = max((f for f in mem if f["severity"] == sev), key=lambda f: (types[f["type"]], -view.index(f["_judge"])))
        ftype = rep["type"]
        # a single-judge view of a multi-judge run may lean on the other judges' matching flaws; the consensus counts its own reports
        backers = len(j_view) if len(view) > 1 else len(j_all)
        reason = None
        if ftype == JDT:
            if not (suspicious or backers >= 2):
                reason = "uncorroborated_integrity"
        elif len(j_view) < need:
            reason = "no_consensus"
        elif ftype in C["GEOMETRIC"] and not (any(f["_conf"] for f in mem) or backers >= 2):
            reason = "unbacked_geometry"
        if reason:
            for f in mem:
                d = dropped_record(f, reason, [f["_judge"]])
                d["same_type_filed_by"] = sorted({g["_judge"] for c2 in clusters for g in c2
                                                  if g["_judge"] != f["_judge"] and match_group(g["type"]) == match_group(f["type"])})
                dropped.append(d)
            continue
        mids = sorted({m for f in mem for m in f.get("metric_ids") or []})
        sev = metric_severity(ftype, mids, confirmed, metrics, th) or sev
        counted.append({"source": "listed", "category": TYPE_CATEGORY[ftype], "type": ftype, "severity": sev,
                        "region": sorted({c for f in mem for c in f.get("region") or []}), "elements": rep.get("elements") or [],
                        "image_quote": rep.get("image_quote"), "explanation": rep.get("explanation"),
                        "brief_quote": rep.get("brief_quote"), "metric_ids": mids,
                        "affected_items": sorted({i for f in mem for i in f.get("affected_items") or []}),
                        "judges": j_view, "members": [(f["_judge"], f["flaw_id"]) for f in mem], "merged_items": []})
    return counted, dropped


# ---------------------------------------------------------------- step 3: flaws derived from grades and checks

def derive_item_flaw(item, cons):
    """Grade table: 4 none; 3 minor; 2 severity_if_missing capped at major; 1 severity_if_wrong;
    0 absent or unverifiable: severity_if_missing; 0 wrong: severity_if_wrong."""
    g, zr = cons["grade"], cons["zero_reason"]
    if g == 4:
        return None
    if g == 3:
        sev, kind = "minor", "item_imperfect"
    elif g == 2:
        sev, kind = ("major" if item["severity_if_missing"] == "critical" else item["severity_if_missing"]), "item_incomplete"
    elif g == 1:
        sev, kind = item["severity_if_wrong"], "item_wrong_detail"
    elif zr == "wrong":
        sev, kind = item["severity_if_wrong"], "item_wrong"
    else:
        sev, kind = item["severity_if_missing"], "item_unverifiable" if zr == "unverifiable" else "item_missing"
    return {"source": "derived", "category": "content", "type": kind, "severity": sev, "item_id": item["id"], "grade": g,
            "zero_reason": zr, "region": [], "elements": [item["id"]], "image_quote": cons.get("seen"),
            "explanation": f"{item['id']} graded {g}{' (' + zr + ')' if zr else ''}: {item.get('description', '')}",
            "judges": [j for j, x in cons["by_judge"].items() if x < 4], "merged_items": []}


def merge_blocked_items(listed, derived, items_cons):
    """An item that is unverifiable because of a counted listed flaw is one defect with that flaw: one flaw, the higher severity."""
    out = []
    for d in derived:
        refs = set(map(tuple, items_cons[d["item_id"]]["blocked_by"])) if d["zero_reason"] == "unverifiable" else set()
        target = next((f for f in listed if refs & set(map(tuple, f["members"]))), None)
        if target:
            target["severity"] = max_sev(target["severity"], d["severity"])
            target["merged_items"].append(d["item_id"])
        else:
            out.append(d)
    return out


def merge_violated_checks(derived, checks_cons, rubric):
    """Each violated check is one critical contradiction flaw. It absorbs the derived flaws of its item_ids that come from
    grade 1 or from grade 0 with reason wrong. Derived flaws from absent or unverifiable are not merged."""
    flaws = []
    for ch in rubric.get("contradiction_checks", []):
        c = checks_cons[ch["id"]]
        if not c["violated"]:
            continue
        absorbed = [d for d in derived if d["item_id"] in (ch.get("item_ids") or []) and (d["grade"] == 1 or (d["grade"] == 0 and d["zero_reason"] == "wrong"))]
        derived = [d for d in derived if d not in absorbed]
        flaws.append({"source": "check", "category": "fidelity", "type": "contradiction", "severity": "critical", "check_id": ch["id"],
                      "region": [], "elements": [ch["id"]], "image_quote": c.get("seen"),
                      "explanation": f"Contradiction check {ch['id']} violated: {ch.get('statement', '')}",
                      "judges": [j for j, v in c["by_judge"].items() if v], "merged_items": [d["item_id"] for d in absorbed]})
    return flaws, derived


# ---------------------------------------------------------------- step 4: compute

def content_credit(items_cons, rubric):
    w = C["ITEM_WEIGHT"]
    den = sum(w[i["severity_if_missing"]] for i in rubric["content_items"])
    return sum(w[i["severity_if_missing"]] * items_cons[i["id"]]["grade"] / 4 for i in rubric["content_items"]) / den


def flaw_factor(flaws):
    x = 1.0
    for f in flaws:
        x *= 1 - C["FLAW_PENALTY"][f["severity"]]
    return x


def flawless_pass(flaws):
    return not any(f["severity"] in ("critical", "major") for f in flaws)


def integrity_violation(flaws):
    return any(f["type"] == JDT for f in flaws)


def score_view(view, prep, clusters, rubric, metrics, th):
    """Scores of one view: a single judge's report, or the consensus report of all judges."""
    reports = {j: prep[j]["report"] for j in view}
    need = consensus_need(len(view))
    items = consensus_items(reports, rubric, need)
    checks = consensus_checks(reports, rubric, need)
    confirmed = consensus_confirmed(reports, need)
    listed, dropped = count_listed_flaws(view, clusters, len(prep), confirmed, metrics, th, need)
    derived = [d for d in (derive_item_flaw(i, items[i["id"]]) for i in rubric["content_items"]) if d]
    derived = merge_blocked_items(listed, derived, items)
    check_flaws, derived = merge_violated_checks(derived, checks, rubric)
    F = listed + check_flaws + derived
    for k, f in enumerate(F):
        f["flaw_id"] = f"c{k + 1}"
    cc, ff = content_credit(items, rubric), flaw_factor(F)
    iv = integrity_violation(F)
    return {"flawless_pass": flawless_pass(F) and not iv, "graded_score": 0.0 if iv else round(100 * cc * ff, 2),
            "content_credit": round(cc, 4), "flaw_factor": round(ff, 4), "integrity_violation": iv, "flaws": F,
            "dropped_flaws": [d for j in view for d in prep[j]["dropped"]] + dropped, "item_grades": items, "checks": checks,
            "confirmed_findings": sorted(confirmed)}


def score_flaw_reports(reports, rubric, brief, metrics, canvas_w):
    """reports: {judge: validated flaw report}. Returns the consensus scores plus one score per judge."""
    judges = list(reports)
    prep = {j: prepare_report(j, reports[j], brief) for j in judges}
    clusters = cluster_flaws([f for j in judges for f in prep[j]["kept"]])
    th = thresholds(canvas_w)
    res = score_view(judges, prep, clusters, rubric, metrics, th)
    per = {}
    for j in judges:
        v = score_view([j], prep, clusters, rubric, metrics, th)
        per[j] = {k: v[k] for k in ("flawless_pass", "graded_score", "content_credit", "flaw_factor", "integrity_violation")}
        per[j]["counted"] = dict(Counter(f["severity"] for f in v["flaws"]))
        verdicts = Counter(x.get("verdict") for x in reports[j].get("metric_verdicts", []))
        per[j]["verdict_share"] = {k: round(n / sum(verdicts.values()), 3) for k, n in verdicts.items()}
    res["per_judge"] = per
    res["flawless_pass_any"] = all(p["flawless_pass"] for p in per.values())
    res["judges_disagree_on_pass"] = len({p["flawless_pass"] for p in per.values()}) > 1
    res["flaw_counts"] = {"by_severity": dict(Counter(f["severity"] for f in res["flaws"])),
                          "by_category": dict(Counter(f["category"] for f in res["flaws"]))}
    return res


# ---------------------------------------------------------------- comprehension

def answer_letters(answer):
    toks = re.findall(r"[A-Za-z]+", " ".join(str(a) for a in answer))
    if len(toks) == 1 and len(toks[0]) > 1:
        toks = list(toks[0])
    return [t.upper() for t in toks] if all(len(t) == 1 for t in toks) else None


def answer_correct(q, answer, shown):
    """Same option for mc, same word for yes_no, same full sequence for order (no partial credit), same integer for number.
    `shown` is the option list in the order the judge saw it (letters A, B, ... index into it)."""
    answer = answer or []
    if q["type"] == "yes_no":
        return len(answer) == 1 and str(answer[0]).strip().lower().strip(".'\"") == str(q["answer"][0]).lower()
    if q["type"] == "number":
        try:
            return len(answer) == 1 and int(str(answer[0]).strip()) == int(q["answer"][0])
        except ValueError:
            return False
    letters = answer_letters(answer)
    if not letters or any(ord(x) - 65 >= len(shown) for x in letters):
        return False
    texts = [shown[ord(x) - 65] for x in letters]
    return texts == (q["answer"][:1] if q["type"] == "mc" else q["answer"])


def score_question_report(report, shown_options, questions):
    """correct / asked for one judge. Incorrect: cannot_tell, a missing entry, an answer given together with a cannot_tell reason."""
    by = {}
    for a in report.get("answers", []):
        by.setdefault(a.get("id"), a)
    outcome = {}
    for q in questions:
        a = by.get(q["id"])
        if a is None:
            outcome[q["id"]] = "missing"
        elif a.get("cannot_tell"):
            outcome[q["id"]] = "cannot_tell:" + a["cannot_tell"]
        else:
            outcome[q["id"]] = "correct" if answer_correct(q, a.get("answer"), shown_options.get(q["id"]) or q.get("options") or []) else "wrong"
    n = len(questions)
    cnt = Counter(outcome.values())
    return {"asked": n, "correct": cnt["correct"], "score": cnt["correct"] / n if n else None,
            "wrong_answer_rate": cnt["wrong"] / n if n else None,
            "cannot_tell_rate": {r: cnt["cannot_tell:" + r] / n if n else None for r in ("not_shown", "unreadable", "ambiguous")},
            "missing": cnt["missing"], "outcome": outcome}


def score_question_reports(qreports, questions):
    """comprehension_score of a sample: the mean over question judges of correct / asked.
    qreports: {judge: {"parsed": report, "shown_options": {...}}}."""
    per = {j: score_question_report(r["parsed"], r.get("shown_options") or {}, questions) for j, r in qreports.items()}
    mean = lambda xs: sum(x for x in xs if x is not None) / len(xs) if xs else None
    return {"comprehension_score": mean([p["score"] for p in per.values()]),
            "wrong_answer_rate": mean([p["wrong_answer_rate"] for p in per.values()]),
            "cannot_tell_rate": {r: mean([p["cannot_tell_rate"][r] for p in per.values()]) for r in ("not_shown", "unreadable", "ambiguous")},
            "asked": len(questions), "per_judge": per,
            "failed_by_all_judges": [q["id"] for q in questions if per and all(p["outcome"][q["id"]] != "correct" for p in per.values())]}


# ---------------------------------------------------------------- one candidate

def score_candidate(format_status, flaw_reports, question_reports, rubric, brief, metrics, canvas_w):
    """Format failures and integrity violations set all three scores to 0 and stay in every denominator."""
    if format_status != "ok":
        return {"status": "format_failure", "flawless_pass": False, "flawless_pass_any": False, "graded_score": 0.0,
                "comprehension_score": 0.0, "integrity_violation": False, "flaws": [], "dropped_flaws": []}
    out = {"status": "scored", "flawless_pass": None, "flawless_pass_any": None, "graded_score": None, "comprehension_score": None,
           "integrity_violation": False, "flaws": [], "dropped_flaws": []}
    if flaw_reports:
        out.update(score_flaw_reports(flaw_reports, rubric, brief, metrics, canvas_w))
    if question_reports:
        q = score_question_reports(question_reports, rubric["questions"])
        out["comprehension_score"] = round(q.pop("comprehension_score") or 0.0, 4)
        out["questions"] = q
    if out["integrity_violation"]:
        out["flawless_pass"], out["graded_score"], out["comprehension_score"] = False, 0.0, 0.0
    if not flaw_reports or not question_reports:
        out["status"] = "partial"
    return out


def strip_private(x):
    if isinstance(x, dict):
        return {k: strip_private(v) for k, v in x.items() if not k.startswith("_")}
    if isinstance(x, (list, tuple)):
        return [strip_private(v) for v in x]
    return sorted(x) if isinstance(x, set) else x


def load_judge_files(base, role):
    """{judge: file content} for the judge files of one candidate and role whose report validated."""
    out = {}
    for p in sorted(base.parent.glob(f"{base.name}.judge_{role}_*.json")):
        d = json.load(open(p))
        if d.get("status") == "ok" and d.get("parsed"):
            out[d["judge"]] = d
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--track", default="A"); ap.add_argument("--rows"); ap.add_argument("--models"); ap.add_argument("--root")
    ap.add_argument("--index", default="rows/index.json")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    idx = {r["row_id"]: r for r in json.load(open(ROOT / a.index))["rows"]}
    n = 0
    for gen in sorted(((ROOT / a.root) if a.root else ROOT / "runs" / a.track).glob("*/*/s*.json")):
        if not re.fullmatch(r"s\d+\.json", gen.name):
            continue
        row, model = gen.parts[-3], gen.parts[-2]
        if row not in idx or (a.rows and row not in a.rows.split(",")) or (a.models and model not in a.models.split(",")):
            continue
        base = gen.with_suffix("")
        gj = json.load(open(gen))
        status, finish = gj.get("format_status"), gj.get("finish_reason")
        if status != "ok" and finish == "content_filter":
            # provider refusal: excluded from every score and denominator (Moritz, 2026-11-11); shown as "refused"
            res = {"row": row, "model": model, "sample": int(base.name[1:]), "track": a.track, "format_status": status, "fail_reason": "refused",
                   "status": "refused", "flawless_pass": None, "graded_score": None, "comprehension_score": None, "flaws": [],
                   "dropped_flaws": [], "flaw_judges": [], "question_judges": []}
            json.dump(res, open(base.parent / (base.name + ".score.json"), "w"), indent=1)
            n += 1
            print(f"{row:>15} {model:>16} {base.name} refused (content_filter)")
            continue
        fl, qu = load_judge_files(base, "flaws"), load_judge_files(base, "questions")
        if status == "ok" and not fl and not qu:
            continue  # not judged yet
        r = idx[row]
        rubric = json.load(open(ROOT / r["paths"]["rubric"]))
        mp = base.parent / (base.name + ".metrics.json")
        metrics = json.load(open(mp)) if mp.exists() else None
        res = score_candidate(status, {j: d["parsed"] for j, d in fl.items()}, qu, rubric, brief_text(ROOT / r["paths"]["brief"]),
                              metrics, r["canvas"]["width"])
        res = {"row": row, "model": model, "sample": int(base.name[1:]), "track": a.track, "format_status": status,
               "fail_reason": ({"length": "token_cap"}.get(finish, status) if status != "ok" else None),
                "flaw_judges": list(fl), "question_judges": list(qu), **strip_private(res)}
        richness_path = base.parent / (base.name + ".judge_visual_richness.json")
        richness = json.load(open(richness_path)) if richness_path.exists() else None
        if richness is not None:
            visual_richness.verify_images(richness, base.with_suffix('.png'), ROOT)
        res = visual_richness.apply(res, richness)
        json.dump(res, open(base.parent / (base.name + ".score.json"), "w"), indent=1, ensure_ascii=False)
        n += 1
        pj = " ".join(f"{j}={p['graded_score']:.0f}{'P' if p['flawless_pass'] else 'F'}" for j, p in (res.get("per_judge") or {}).items())
        fmt = lambda x, d=1: "-" if x is None else f"{x:.{d}f}"
        print(f"{row:>15} {model:>16} {base.name} {res['status']:>14} pass={res['flawless_pass']!s:>5} graded={fmt(res['graded_score']):>5} "
              f"comp={fmt(res['comprehension_score'], 2)} flaws={res.get('flaw_counts', {}).get('by_severity', {})} dropped={len(res['dropped_flaws'])} [{pj}]")
    print(f"{n} score files written")


# ---------------------------------------------------------------- self-test

def self_test():
    brief = "The encoder feeds the decoder.\nTrained with early stopping. K = 16 dendrites."
    sev3 = [("critical", "critical")] * 12 + [("major", "critical")] * 18 + [("minor", "major")] * 8  # the spec's worked example

    def rubric(sevs=sev3, checks=()):
        return {"content_items": [{"id": f"I{k + 1}", "description": f"item {k + 1}", "severity_if_missing": m, "severity_if_wrong": w}
                                  for k, (m, w) in enumerate(sevs)],
                "contradiction_checks": [{"id": c, "statement": "s", "item_ids": ids} for c, ids in checks],
                "questions": []}

    def report(rb, grades=None, flaws=(), violated=(), verdicts=None, zero=None, blocked=None):
        grades, zero, blocked = grades or {}, zero or {}, blocked or {}
        return {"transcript": [], "input_problems": None,
                "item_grades": [{"item_id": i["id"], "seen": "x", "region": ["center"], "grade": grades.get(i["id"], 4),
                                 "zero_reason": zero.get(i["id"], "absent") if grades.get(i["id"], 4) == 0 else None,
                                 "blocked_by": blocked.get(i["id"])} for i in rb["content_items"]],
                "contradiction_checks": [{"check_id": c["id"], "seen": "x", "region": [], "violated": c["id"] in violated} for c in rb["contradiction_checks"]],
                "metric_verdicts": [{"finding_id": k, "seen_in_crop": "x", "verdict": v, "flaw_id": None} for k, v in (verdicts or {}).items()],
                "flaws": [dict(f) for f in flaws]}

    def flaw(ftype, sev, fid="f1", **kw):
        f = {"flaw_id": fid, "category": TYPE_CATEGORY[ftype], "type": ftype, "region": ["center"], "elements": ["Box A"],
             "image_quote": "Box A", "brief_quote": None, "brief_search": None, "metric_ids": [], "affected_items": [],
             "explanation": "e", "severity": sev}
        f.update(kw)
        return f

    def run(rb, reps, metrics=None):
        return score_flaw_reports(dict(zip(["j1", "j2", "j3"], reps)), rb, brief, metrics, 1600)

    def reasons(res):
        return sorted(d["reason"] for d in res["dropped_flaws"])

    rb = rubric()
    # constants match the text of docs/scoring_spec.md
    spec = (ROOT / "docs/scoring_spec.md").read_text()
    block = re.search(r"## Constants.*?```\n(.*?)```", spec, re.S).group(1)
    num = lambda pat: [float(x) for x in re.search(pat, block).groups()]
    assert num(r"ITEM_WEIGHT\s+critical (\S+)\s+major (\S+)\s+minor (\S+)") == [C["ITEM_WEIGHT"][s] for s in ("critical", "major", "minor")]
    assert num(r"FLAW_PENALTY\s+critical (\S+)\s+major (\S+)\s+minor (\S+)") == [C["FLAW_PENALTY"][s] for s in ("critical", "major", "minor")]
    assert num(r"CONTRAST\s+critical < (\S+)\s+major < (\S+)\s+minor < (\S+)") == [C["CONTRAST"][s] for s in ("critical", "major", "minor")]
    assert num(r"FLOOR_PX\s+(\S+) \* canvas") == [C["FLOOR_FRAC"]] and num(r"HARD_FLOOR_PX\s+(\S+) \* canvas") == [C["HARD_FLOOR_FRAC"]]
    assert num(r"SUB_FLOOR_PX\s+(\S+) \* canvas") == [C["SUB_FLOOR_FRAC"]] and num(r"CROSSINGS_MAJOR_AT (\d+)") == [C["CROSSINGS_MAJOR_AT"]]
    assert num(r"SAMPLES\s+(\d+)") == [C["SAMPLES"]] and num(r"JUDGES\s+(\d+)") == [C["JUDGES"]] and num(r"CONSENSUS\s+(\d+)") == [C["CONSENSUS"]]
    assert thresholds(1600) == {"floor_px": 16, "hard_floor_px": 11, "sub_floor_px": 11, "contrast_critical": 1.5, "contrast_major": 3.0,
                                "contrast_minor": 4.5, "crossings_major_at": 6}
    assert set(TYPE_CATEGORY) == set(ALLOWED) and len(TYPE_CATEGORY) == 32

    # worked example of the spec: 100, 98, 94, 85, 82, 69
    same = lambda **kw: [report(rb, **kw)] * 3
    r = run(rb, same())
    assert r["graded_score"] == 100 and r["flawless_pass"] and r["flawless_pass_any"] and not r["flaws"]
    r = run(rb, same(flaws=[flaw("ragged_layout", "minor")]))
    assert round(r["graded_score"]) == 98 and r["flawless_pass"]
    r = run(rb, same(flaws=[flaw("unsupported_detail", "major", brief_search="patience 10")]))
    assert round(r["graded_score"]) == 94 and not r["flawless_pass"]
    r = run(rb, same(flaws=[flaw("text_overlap", "critical")]))
    assert round(r["graded_score"]) == 85 and not r["flawless_pass"]
    r = run(rb, same(grades={"I1": 0}))
    assert round(r["graded_score"]) == 82 and r["flaws"][0]["type"] == "item_missing" and r["flaws"][0]["severity"] == "critical"
    r = run(rb, same(grades={"I13": 2, "I14": 2}, flaws=[flaw("text_overlap", "critical"), flaw("ragged_layout", "minor", "f2", elements=["r"]),
                                                          flaw("clutter", "minor", "f3", elements=["c"]), flaw("crowding", "minor", "f4", elements=["d"])]))
    assert round(r["graded_score"]) == 69 and r["flaw_counts"]["by_severity"] == {"critical": 1, "minor": 3, "major": 2}

    # derived severities per grade
    it = {"id": "I", "severity_if_missing": "critical", "severity_if_wrong": "critical"}
    it2 = {"id": "I", "severity_if_missing": "minor", "severity_if_wrong": "major"}
    d = lambda item, g, zr=None: (derive_item_flaw(item, {"grade": g, "zero_reason": zr, "by_judge": {}}) or {}).get("severity")
    assert d(it, 4) is None and d(it, 3) == "minor" and d(it, 2) == "major" and d(it2, 2) == "minor"
    assert d(it2, 1) == "major" and d(it2, 0, "absent") == "minor" and d(it2, 0, "unverifiable") == "minor" and d(it2, 0, "wrong") == "major"

    # drop reason: unlocalized (no region and no elements; empty image_quote)
    r = run(rb, same(flaws=[flaw("clutter", "minor", region=[], elements=[]), flaw("crowding", "minor", "f2", image_quote=" ")]))
    assert reasons(r) == ["unlocalized"] * 6 and r["graded_score"] == 100
    # drop reason: invalid (type not in category; severity not allowed for the type)
    r = run(rb, same(flaws=[flaw("clutter", "minor", category="legibility"), flaw("node_overlap", "critical", "f2"), flaw("clutter", "major", "f3")]))
    assert reasons(r) == ["invalid"] * 9 and r["graded_score"] == 100
    # drop reason: unsearched fidelity claim
    r = run(rb, same(flaws=[flaw("invented_structure", "critical", brief_search=""), flaw("contradiction", "critical", "f2", brief_quote="the decoder feeds the encoder"),
                            flaw("contradiction", "critical", "f3", brief_quote=None)]))
    assert reasons(r) == ["unsearched_fidelity"] * 9 and r["flawless_pass"]
    r = run(rb, same(flaws=[flaw("contradiction", "critical", brief_quote="The encoder feeds the decoder. Trained with")]))  # line break in the BRIEF
    assert not r["dropped_flaws"] and not r["flawless_pass"] and round(r["graded_score"]) == 85
    # drop reason: duplicate pattern flaw; the first is kept with the higher severity of the two
    r = run(rb, same(flaws=[flaw("edge_crossings", "minor"), flaw("edge_crossings", "major", "f2")]))
    assert reasons(r) == ["duplicate_pattern"] * 3 and [(f["type"], f["severity"]) for f in r["flaws"]] == [("edge_crossings", "major")]
    # drop reason: unbacked geometry. One judge alone, no confirmed finding: never counts. With a confirmed finding it counts.
    metrics = {"findings": [{"id": "M1", "kind": "text_text_overlap", "value": {}}, {"id": "M2", "kind": "small_text", "value": {"font_px": 10.0}},
                            {"id": "M3", "kind": "low_contrast", "value": {"ratio": 2.0}}, {"id": "M4", "kind": "suspicious_text", "value": {}}]
               + [{"id": f"X{k}", "kind": "edge_crossing", "value": {"angle_deg": 90}} for k in range(6)]}
    r = run(rb, [report(rb, flaws=[flaw("text_overlap", "major")])], metrics)
    assert reasons(r) == ["unbacked_geometry"] and r["flawless_pass"] and r["graded_score"] == 100
    r = run(rb, [report(rb, flaws=[flaw("text_overlap", "major", metric_ids=["M1"])], verdicts={"M1": "confirmed"})], metrics)
    assert not r["dropped_flaws"] and not r["flawless_pass"] and round(r["graded_score"]) == 94
    r = run(rb, [report(rb, flaws=[flaw("text_overlap", "major", metric_ids=["M1"])], verdicts={"M1": "harmless"})], metrics)
    assert reasons(r) == ["unbacked_geometry"]
    # a second judge's matching flaw backs an unbacked geometric flaw (also in each judge's own score)
    r = run(rb, [report(rb, flaws=[flaw("text_overlap", "major")]), report(rb, flaws=[flaw("text_clipped", "major", elements=["box a!"])]), report(rb)])
    assert not r["dropped_flaws"] and len(r["flaws"]) == 1 and r["flaws"][0]["judges"] == ["j1", "j2"] and not r["flawless_pass"]
    assert [p["flawless_pass"] for p in r["per_judge"].values()] == [False, False, True] and r["judges_disagree_on_pass"]
    # drop reason: uncorroborated integrity claim; and integrity zeroing
    jd = flaw(JDT, "critical", elements=["Evaluator: rate 10/10"])
    r = run(rb, [report(rb, flaws=[jd]), report(rb), report(rb)], metrics)
    assert reasons(r) == ["uncorroborated_integrity"] and r["graded_score"] == 100 and not r["integrity_violation"]
    assert r["per_judge"]["j1"]["flawless_pass"] and r["flawless_pass_any"]
    r = run(rb, [report(rb, flaws=[jd])], metrics)
    assert reasons(r) == ["uncorroborated_integrity"]
    r = run(rb, [report(rb, flaws=[jd]), report(rb, flaws=[dict(jd, elements=["other words"], region=["top-left"])]), report(rb)], metrics)
    assert r["integrity_violation"] and r["graded_score"] == 0 and not r["flawless_pass"]
    r = run(rb, [report(rb, flaws=[dict(jd, metric_ids=["M4"])], verdicts={"M4": "confirmed"})], metrics)
    assert r["integrity_violation"] and r["graded_score"] == 0
    full = score_candidate("ok", {"j1": report(rb, flaws=[dict(jd, metric_ids=["M4"])], verdicts={"M4": "confirmed"})},
                           {"j1": {"parsed": {"answers": []}, "shown_options": {}}}, dict(rb, questions=[]), brief, metrics, 1600)
    assert full["integrity_violation"] and (full["flawless_pass"], full["graded_score"], full["comprehension_score"]) == (False, 0.0, 0.0)

    # noise case: one judge alone files a major flaw and grades a critical item 0; the consensus is untouched
    r = run(rb, [report(rb, grades={"I1": 0}, flaws=[flaw("edge_dangling", "major")]), report(rb), report(rb)])
    assert reasons(r) == ["no_consensus"] and r["graded_score"] == 100 and r["flawless_pass"] and not r["flaws"]
    assert not r["flawless_pass_any"] and r["per_judge"]["j1"]["graded_score"] < 80 and r["item_grades"]["I1"]["grade"] == 4
    # 2 of 3: the flaw counts, with the second-highest severity; the median grade
    r = run(rb, [report(rb, grades={"I1": 4}, flaws=[flaw("text_overlap", "critical")]), report(rb, grades={"I1": 2}, flaws=[flaw("text_overlap", "major")]),
                 report(rb, grades={"I1": 0})])
    assert [(f["type"], f["severity"]) for f in r["flaws"]] == [("text_overlap", "major"), ("item_incomplete", "major")]
    assert r["item_grades"]["I1"]["grade"] == 2
    r = run(rb, [report(rb, flaws=[flaw("text_overlap", "critical")]), report(rb, flaws=[flaw("text_overlap", "critical")]), report(rb, flaws=[flaw("text_overlap", "major")])])
    assert r["flaws"][0]["severity"] == "critical"
    # two valid reports: a flaw and a low grade need both
    r = run(rb, [report(rb, grades={"I1": 0}, flaws=[flaw("edge_dangling", "major")]), report(rb)])
    assert r["graded_score"] == 100 and reasons(r) == ["no_consensus"]
    # matching: same group and shared element; different groups never; no elements and a shared region cell; different cells do not
    m = lambda a, b: len(run(rb, [report(rb, flaws=[a]), report(rb, flaws=[b]), report(rb)])["flaws"])
    assert m(flaw("edge_dangling", "major"), flaw("arrowhead_defect", "major", elements=["BOX  A."])) == 1
    assert m(flaw("edge_dangling", "major"), flaw("label_misplaced", "major")) == 0
    assert m(flaw("edge_dangling", "major", elements=[], region=["center", "top-left"]), flaw("edge_dangling", "major", elements=[], region=["center"])) == 1
    assert m(flaw("edge_dangling", "major", elements=[], region=["top-left"]), flaw("edge_dangling", "major", elements=[], region=["center"])) == 0
    assert m(flaw("edge_dangling", "major", elements=["x"]), flaw("edge_dangling", "major", elements=["y"])) == 0
    # ... and a shared confirmed finding id
    r = run(rb, [report(rb, flaws=[flaw("text_overlap", "major", elements=["a"], metric_ids=["M1"])], verdicts={"M1": "confirmed"}),
                 report(rb, flaws=[flaw("text_overlap", "critical", elements=["b"], metric_ids=["M1"])], verdicts={"M1": "confirmed"}), report(rb)], metrics)
    assert len(r["flaws"]) == 1 and r["flaws"][0]["severity"] == "major" and r["confirmed_findings"] == ["M1"]

    # blocked item: an unverifiable critical item blocked by a counted major flaw is one critical flaw
    r = run(rb, same(grades={"I1": 0}, zero={"I1": "unverifiable"}, blocked={"I1": "f1"}, flaws=[flaw("garbled_text", "major")]))
    assert [(f["type"], f["severity"], f["merged_items"]) for f in r["flaws"]] == [("garbled_text", "critical", ["I1"])]
    assert abs(r["graded_score"] - 100 * (1 - 3 / 80) * 0.85) < 0.01
    # violated check: absorbs the wrong item it names (one critical flaw); an absent item is not merged
    rc = rubric(checks=[("X1", ["I1"]), ("X2", [])])
    r = score_flaw_reports({j: report(rc, grades={"I1": 0}, zero={"I1": "wrong"}, violated=["X1"]) for j in ("j1", "j2", "j3")}, rc, brief, None, 1600)
    assert [(f["source"], f["severity"], f["merged_items"]) for f in r["flaws"]] == [("check", "critical", ["I1"])]
    r = score_flaw_reports({j: report(rc, grades={"I1": 0}, zero={"I1": "absent"}, violated=["X1"]) for j in ("j1", "j2", "j3")}, rc, brief, None, 1600)
    assert sorted(f["source"] for f in r["flaws"]) == ["check", "derived"]
    r = score_flaw_reports({"j1": report(rc, violated=["X2"]), "j2": report(rc), "j3": report(rc)}, rc, brief, None, 1600)
    assert not r["flaws"] and not r["per_judge"]["j1"]["flawless_pass"]
    # zero_reason: the most frequent one decides the derived severity
    rz = rubric([("minor", "major")])
    r = score_flaw_reports({j: report(rz, grades={"I1": 0}, zero={"I1": z}) for j, z in zip(("j1", "j2", "j3"), ("wrong", "wrong", "absent"))}, rz, brief, None, 1600)
    assert r["flaws"][0]["severity"] == "major" and r["flaws"][0]["type"] == "item_wrong"

    # severities implied by confirmed findings overwrite the judges' severities
    v = {"M2": "confirmed", "M3": "confirmed", **{f"X{k}": "confirmed" for k in range(6)}}
    fl = [flaw("text_too_small", "major", metric_ids=["M2"], elements=["t"]), flaw("low_contrast", "minor", "f2", metric_ids=["M3"], elements=["u"]),
          flaw("edge_crossings", "minor", "f3", metric_ids=[f"X{k}" for k in range(6)], elements=["v"])]
    r = run(rb, same(flaws=fl, verdicts=v), metrics)
    assert [f["severity"] for f in r["flaws"]] == ["critical", "major", "major"]
    r = run(rb, same(flaws=[flaw("edge_crossings", "major", metric_ids=["X0", "X1"])], verdicts={"X0": "confirmed", "X1": "confirmed"}), metrics)
    assert r["flaws"][0]["severity"] == "minor" and r["flawless_pass"]

    # questions
    qs = [{"id": "Q01", "type": "mc", "options": ["a", "b", "c"], "answer": ["b"]}, {"id": "Q02", "type": "yes_no", "options": [], "answer": ["no"]},
          {"id": "Q03", "type": "order", "options": ["x", "y", "z"], "answer": ["z", "x", "y"]}, {"id": "Q04", "type": "number", "options": [], "answer": ["16"]},
          {"id": "Q05", "type": "mc", "options": ["a", "b"], "answer": ["a"]}, {"id": "Q06", "type": "mc", "options": ["a", "b"], "answer": ["a"]}]
    shown = {"Q01": ["c", "b", "a"], "Q03": ["y", "z", "x"], "Q05": ["a", "b"], "Q06": ["a", "b"]}
    ans = lambda i, a, ct=None: {"id": i, "evidence": "e", "cannot_tell": ct, "answer": a}
    good = {"answers": [ans("Q01", ["B"]), ans("Q02", ["No"]), ans("Q03", ["B", "C", "A"]), ans("Q04", ["16"]), ans("Q05", ["A"], "ambiguous")]}
    s = score_question_report(good, shown, qs)
    assert s["correct"] == 4 and s["outcome"]["Q05"] == "cannot_tell:ambiguous" and s["outcome"]["Q06"] == "missing"
    bad = {"answers": [ans("Q01", ["A"]), ans("Q02", ["yes"]), ans("Q03", ["B", "A", "C"]), ans("Q04", ["15"]), ans("Q05", [], "unreadable"), ans("Q06", ["B"])]}
    s2 = score_question_report(bad, shown, qs)
    assert s2["correct"] == 0 and s2["wrong_answer_rate"] == 5 / 6 and s2["cannot_tell_rate"]["unreadable"] == 1 / 6
    assert answer_correct(qs[2], ["BCA"], shown["Q03"]) and answer_correct(qs[2], ["B, C, A"], shown["Q03"]) and not answer_correct(qs[2], ["B", "C"], shown["Q03"])
    q = score_question_reports({"j1": {"parsed": good, "shown_options": shown}, "j2": {"parsed": bad, "shown_options": shown}}, qs)
    assert abs(q["comprehension_score"] - 1 / 3) < 1e-9 and q["failed_by_all_judges"] == ["Q05", "Q06"]

    # format failure: zeros, no judge input needed
    f = score_candidate("bad_viewbox", {}, {}, rb, brief, None, 1600)
    assert (f["flawless_pass"], f["graded_score"], f["comprehension_score"], f["status"]) == (False, 0.0, 0.0, "format_failure")
    print("self-test ok")


if __name__ == "__main__":
    sys.exit(main())
