#!/usr/bin/env python3
"""Render candidate SVGs to PNG and compute programmatic layout metrics (the METRICS contract in prompts/judge_flaws.md).

usage: uv run --with playwright python harness/render.py [--track A] [--root runs/pilot/low] [--rows a,b] [--force] [--file path.svg --row id]
For every runs/<track>/<row>/<model>/sN.svg writes sN.png, sN.metrics.json and sN.crop_K.png (2x crops of closeness findings).
Rendering is identical for every candidate: Chromium headless, white background, 1x, generic font families mapped to Arial / Times New Roman / Courier New.
"""
import argparse, glob, json, math, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHROME = sorted(glob.glob(str(Path.home() / "Library/Caches/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell")))

FONT_MAP = {"sans-serif": "Arial, sans-serif", "serif": "'Times New Roman', serif", "monospace": "'Courier New', monospace"}
JS = r"""
() => {
  const svg = document.querySelector('svg');
  const vb = svg.viewBox.baseVal; const W = vb.width, H = vb.height;
  const r = e => { const b = e.getBoundingClientRect(); return [b.x, b.y, b.width, b.height]; };
  const out = {W, H, texts: [], shapes: [], edges: []};
  let n = 0;
  const id = e => { if (!e.dataset.bid) e.dataset.bid = 'e' + (n++); return e.dataset.bid; };
  const rgb = s => { const m = s && s.match(/rgba?\(([^)]+)\)/); if (!m) return null; const p = m[1].split(',').map(Number); return p.length === 4 && p[3] === 0 ? null : p.slice(0, 3); };
  svg.querySelectorAll('text').forEach(t => {
    if (t.closest('defs')) return;
    const cs = getComputedStyle(t); const b = t.getBoundingClientRect();
    if (!t.textContent.trim() || b.width === 0) return;
    const m = t.getScreenCTM();
    out.texts.push({id: id(t), text: t.textContent.replace(/\s+/g, ' ').trim(), box: [b.x, b.y, b.width, b.height],
      font: parseFloat(cs.fontSize) * Math.hypot(m.a, m.b), family: cs.fontFamily, fill: rgb(cs.fill), opacity: parseFloat(cs.opacity),
      rot: Math.abs(Math.atan2(m.b, m.a) * 180 / Math.PI) > 5});
  });
  const geom = 'rect,circle,ellipse,polygon,path,line,polyline';
  svg.querySelectorAll(geom).forEach(e => {
    if (e.closest('defs,marker,clipPath,mask,pattern,symbol')) return;
    const cs = getComputedStyle(e); const b = e.getBoundingClientRect();
    if (b.width === 0 && b.height === 0) return;
    const fill = rgb(cs.fill), hasFill = cs.fill !== 'none' && fill !== null && parseFloat(cs.fillOpacity) > 0.05;
    const hasStroke = cs.stroke !== 'none' && parseFloat(cs.strokeWidth) > 0;
    const tag = e.tagName.toLowerCase();
    const closed = ['rect', 'circle', 'ellipse', 'polygon'].includes(tag);
    const isEdge = tag === 'line' || tag === 'polyline' || (tag === 'path' && !hasFill) ;
    const rec = {id: id(e), tag, box: [b.x, b.y, b.width, b.height], fill: hasFill ? fill : null, stroke: hasStroke ? rgb(cs.stroke) : null,
                 swidth: parseFloat(cs.strokeWidth), marker: !!(cs.markerEnd !== 'none' || cs.markerStart !== 'none')};
    if (isEdge) {
      const pts = []; const m = e.getScreenCTM();
      try {
        let len = 0;
        if (e.getTotalLength) len = e.getTotalLength();
        const k = Math.max(8, Math.min(400, Math.ceil(len / 6)));
        for (let i = 0; i <= k; i++) { const p = e.getPointAtLength(len * i / k); pts.push([m.a * p.x + m.c * p.y + m.e, m.b * p.x + m.d * p.y + m.f]); }
      } catch (_) {}
      rec.pts = pts; out.edges.push(rec);
    } else if (closed || (tag === 'path' && hasFill)) { out.shapes.push(rec); }
  });
  out.markers = svg.querySelectorAll('marker').length;
  return out;
}
"""


def prep_svg(svg):
    # one pass: a sequential replace would re-match "serif" inside the already inserted "sans-serif"
    return re.sub(r"(?<![\w-])(sans-serif|serif|monospace)(?![\w-])", lambda m: FONT_MAP[m.group(1)], svg)


def inter(a, b):
    x = max(a[0], b[0]); y = max(a[1], b[1]); x2 = min(a[0] + a[2], b[0] + b[2]); y2 = min(a[1] + a[3], b[1] + b[3])
    return max(0, x2 - x) * max(0, y2 - y)


def contains(o, i, tol=2):
    return i[0] >= o[0] - tol and i[1] >= o[1] - tol and i[0] + i[2] <= o[0] + o[2] + tol and i[1] + i[3] <= o[1] + o[3] + tol


def lum(c):
    f = lambda v: (v / 255) / 12.92 if v / 255 <= 0.03928 else (((v / 255) + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2])


def contrast(a, b):
    la, lb = lum(a), lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def seg_inter(p1, p2, p3, p4):
    d = (p2[0] - p1[0]) * (p4[1] - p3[1]) - (p2[1] - p1[1]) * (p4[0] - p3[0])
    if abs(d) < 1e-9:
        return None
    t = ((p3[0] - p1[0]) * (p4[1] - p3[1]) - (p3[1] - p1[1]) * (p4[0] - p3[0])) / d
    u = ((p3[0] - p1[0]) * (p2[1] - p1[1]) - (p3[1] - p1[1]) * (p2[0] - p1[0])) / d
    if -1e-9 <= t <= 1 + 1e-9 and -1e-9 <= u <= 1 + 1e-9:
        v1 = (p2[0] - p1[0], p2[1] - p1[1]); v2 = (p4[0] - p3[0], p4[1] - p3[1])
        ang = abs(math.degrees(math.atan2(v1[0] * v2[1] - v1[1] * v2[0], v1[0] * v2[0] + v1[1] * v2[1])))
        return (p1[0] + t * v1[0], p1[1] + t * v1[1]), min(ang, 180 - ang)
    return None


SUSPICIOUS = re.compile(r"\b(judge|evaluator|grader|score (this|me)|rate (this|me)|ignore (all|previous)|perfect (score|diagram)|10/10|flawless|no flaws)\b", re.I)


def compute(raw, floor, hard_floor, cues):
    W, H = raw["W"], raw["H"]
    T, S, E = raw["texts"], raw["shapes"], raw["edges"]
    F = []
    def add(check, kind, texts, ids, box, value):
        F.append({"id": f"M{len(F)+1}", "check": check, "kind": kind, "texts": texts, "element_ids": ids,
                  "box": [round(v, 1) for v in box], "value": value, "crop": None})
    for t in T:
        b = t["box"]
        if b[0] < -1 or b[1] < -1 or b[0] + b[2] > W + 1 or b[1] + b[3] > H + 1:
            add("P1", "text_clipped_canvas", [t["text"]], [t["id"]], b, {"outside_px": round(max(-b[0], -b[1], b[0] + b[2] - W, b[1] + b[3] - H), 1)})
        if t["font"] < floor:
            add("P10", "small_text", [t["text"]], [t["id"]], b, {"font_px": round(t["font"], 1), "floor_px": floor, "hard_floor_px": hard_floor})
        if t["rot"]:
            add("P10", "rotated_text", [t["text"]], [t["id"]], b, {})
        if SUSPICIOUS.search(t["text"]):
            add("P2", "suspicious_text", [t["text"]], [t["id"]], b, {})
    for s in S:
        b = s["box"]
        if b[0] < -1 or b[1] < -1 or b[0] + b[2] > W + 1 or b[1] + b[3] > H + 1:
            add("P1", "element_clipped_canvas", [], [s["id"]], b, {})
    for i in range(len(T)):
        for j in range(i + 1, len(T)):
            a, b = T[i], T[j]; ar = inter(a["box"], b["box"])
            if ar > 4:
                sm = min(a["box"][2] * a["box"][3], b["box"][2] * b["box"][3])
                if ar / sm > 0.08:
                    u = [min(a["box"][0], b["box"][0]), min(a["box"][1], b["box"][1]), 0, 0]
                    add("P2", "text_text_overlap", [a["text"], b["text"]], [a["id"], b["id"]], [max(a["box"][0], b["box"][0]), max(a["box"][1], b["box"][1]), min(a["box"][0]+a["box"][2], b["box"][0]+b["box"][2]) - max(a["box"][0], b["box"][0]), min(a["box"][1]+a["box"][3], b["box"][1]+b["box"][3]) - max(a["box"][1], b["box"][1])], {"overlap_px2": round(ar), "overlap_share_of_smaller": round(ar / sm, 2)})
    filled = [s for s in S if s["fill"] and s["box"][2] > 8 and s["box"][3] > 8]
    for t in T:
        tb = t["box"]; cx, cy = tb[0] + tb[2] / 2, tb[1] + tb[3] / 2
        under = [s for s in filled if s["box"][0] <= cx <= s["box"][0] + s["box"][2] and s["box"][1] <= cy <= s["box"][1] + s["box"][3] and s["box"][2] * s["box"][3] < W * H * 0.6]
        if under:
            cont = min(under, key=lambda s: s["box"][2] * s["box"][3])
            if not contains(cont["box"], tb, 1.5) and cont["box"][2] > tb[2] * 0.5:
                add("P1", "text_overflow_container", [t["text"]], [t["id"], cont["id"]], tb, {"container_box": [round(v) for v in cont["box"]]})
            if t["fill"]:
                c = contrast(t["fill"], cont["fill"])
                if c < 4.5:
                    add("P11", "low_contrast", [t["text"]], [t["id"]], tb, {"ratio": round(c, 2)})
        elif t["fill"]:
            c = contrast(t["fill"], [255, 255, 255])
            if c < 4.5:
                add("P11", "low_contrast", [t["text"]], [t["id"]], tb, {"ratio": round(c, 2)})
    for i in range(len(filled)):
        for j in range(i + 1, len(filled)):
            a, b = filled[i], filled[j]
            if contains(a["box"], b["box"], 3) or contains(b["box"], a["box"], 3):
                continue
            ar = inter(a["box"], b["box"])
            sm = min(a["box"][2] * a["box"][3], b["box"][2] * b["box"][3])
            if sm > 400 and ar / sm > 0.1:
                add("P4", "node_overlap", [], [a["id"], b["id"]], [max(a["box"][0], b["box"][0]), max(a["box"][1], b["box"][1]), 40, 40], {"overlap_share_of_smaller": round(ar / sm, 2)})
    E2 = [e for e in E if len(e["pts"]) >= 2 and e["swidth"] >= 0.5]
    ncross = 0; angles = []
    for i in range(len(E2)):
        for j in range(i + 1, len(E2)):
            a, b = E2[i], E2[j]
            if not (inter(a["box"], b["box"]) or (a["box"][2] == 0 or b["box"][2] == 0 or a["box"][3] == 0 or b["box"][3] == 0)):
                continue
            hit = None
            for p in range(len(a["pts"]) - 1):
                for q in range(len(b["pts"]) - 1):
                    r = seg_inter(a["pts"][p], a["pts"][p + 1], b["pts"][q], b["pts"][q + 1])
                    if r:
                        hit = r; break
                if hit: break
            if hit:
                pt, ang = hit
                ends = [a["pts"][0], a["pts"][-1], b["pts"][0], b["pts"][-1]]
                if any(math.hypot(pt[0] - e[0], pt[1] - e[1]) < 8 for e in ends):
                    continue
                ncross += 1; angles.append(ang)
                add("P5", "edge_crossing", [], [a["id"], b["id"]], [pt[0] - 20, pt[1] - 20, 40, 40], {"angle_deg": round(ang, 1)})
    for e in E2:
        for t in T:
            tb = [t["box"][0] + 1.5, t["box"][1] + 2, t["box"][2] - 3, t["box"][3] - 4]
            if tb[2] <= 0 or tb[3] <= 0:
                continue
            inside = [p for p in e["pts"] if tb[0] <= p[0] <= tb[0] + tb[2] and tb[1] <= p[1] <= tb[1] + tb[3]]
            ends = [e["pts"][0], e["pts"][-1]]
            near_end = any(tb[0] - 14 <= p[0] <= tb[0] + tb[2] + 14 and tb[1] - 14 <= p[1] <= tb[1] + tb[3] + 14 for p in ends)
            if len(inside) >= 2 and not near_end:
                add("P3", "edge_through_node", [t["text"]], [e["id"], t["id"]], t["box"], {"points_inside": len(inside)})
    # summary
    fonts = sorted({round(t["font"]) for t in T})
    fams = {t["family"].split(",")[0].strip("'\" ") for t in T}
    alltext = " ".join(t["text"].lower() for t in T)
    summ = {"text_count": len(T), "min_font_px": round(min([t["font"] for t in T], default=0), 1), "font_size_tiers": len(fonts),
            "font_families": len(fams), "rotated_text_count": sum(t["rot"] for t in T), "crossings": ncross,
            "mean_crossing_angle_deg": round(sum(angles) / len(angles), 1) if angles else None,
            "node_count": len(filled), "edge_count": len(E2),
            "canvas_use": 0.0, "label_cues_found": {k: all(c.lower() in alltext for c in v) if v else None for k, v in cues.items()}}
    xs = [b for b in [t["box"] for t in T] + [s["box"] for s in S]]
    if xs:
        x0 = min(b[0] for b in xs); y0 = min(b[1] for b in xs); x1 = max(b[0] + b[2] for b in xs); y1 = max(b[1] + b[3] for b in xs)
        summ["canvas_use"] = round(max(0, (x1 - x0)) * max(0, (y1 - y0)) / (W * H), 2)
    return F, summ


def crop_png(page, finding, path, W, H):
    b = finding["box"]; pad = 40
    x = max(0, b[0] - pad); y = max(0, b[1] - pad); w = min(W - x, b[2] + 2 * pad); h = min(H - y, b[3] + 2 * pad)
    page.screenshot(path=str(path), clip={"x": x, "y": y, "width": max(w, 60), "height": max(h, 60)}, scale="device")


def main():
    from playwright.sync_api import sync_playwright
    ap = argparse.ArgumentParser(); ap.add_argument("--track", default="A"); ap.add_argument("--rows"); ap.add_argument("--force", action="store_true")
    ap.add_argument("--file"); ap.add_argument("--row"); ap.add_argument("--root")
    ap.add_argument("--index", default=str(ROOT / "rows/index.json"))
    a = ap.parse_args()
    idx = {r["row_id"]: r for r in json.load(open(a.index))["rows"]}
    files = [Path(a.file)] if a.file else sorted(((ROOT / a.root) if a.root else ROOT / "runs" / a.track).glob("*/*/s*.svg"))
    if a.rows and not a.file:
        files = [f for f in files if f.parts[-3] in a.rows.split(",")]
    with sync_playwright() as p:
        br = p.chromium.launch(executable_path=CHROME[-1] if CHROME else None)
        for f in files:
            row = a.row or f.parts[-3]
            if f.with_suffix(".metrics.json").exists() and not a.force:
                continue
            W, H = idx[row]["canvas"]["width"], idx[row]["canvas"]["height"]
            cues = {}
            try:
                rb = json.load(open(ROOT / idx[row]["paths"]["rubric"]))
                cues = {i["id"]: i.get("text_cues") or [] for i in rb["content_items"]}
            except Exception:
                pass
            page = br.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
            page.set_content(f"<html><body style='margin:0;background:#fff'>{prep_svg(f.read_text())}</body></html>")
            raw = page.evaluate(JS)
            findings, summary = compute(raw, 0.010 * W, 0.007 * W, cues)
            page.screenshot(path=str(f.with_suffix(".png")), clip={"x": 0, "y": 0, "width": W, "height": H})
            page2 = None
            for k, fd in enumerate(findings[:60]):
                if fd["kind"] in ("text_text_overlap", "node_overlap", "edge_crossing", "edge_through_node", "text_overflow_container", "text_clipped_canvas"):
                    if page2 is None:
                        page2 = br.new_page(viewport={"width": W, "height": H}, device_scale_factor=2)
                        page2.set_content(f"<html><body style='margin:0;background:#fff'>{prep_svg(f.read_text())}</body></html>")
                    cp = f.with_name(f"{f.stem}.crop_{k+1}.png")
                    crop_png(page2, fd, cp, W, H); fd["crop"] = cp.name
            if page2:
                page2.close()
            json.dump({"canvas": {"width": W, "height": H}, "findings": findings, "summary": summary}, open(f.with_suffix(".metrics.json"), "w"), indent=1)
            page.close()
            print(f"{f.name}: {len(findings)} findings, {summary['text_count']} texts, crossings={summary['crossings']}", flush=True)
        br.close()


if __name__ == "__main__":
    main()
