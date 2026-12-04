#!/usr/bin/env python3
"""Build the BRIEF of one diagram-bench row from the paper source.

Implements "Brief construction" in docs/scoring_spec.md:

    BRIEF = abstract + caption of the target figure + full text of every selected section

A section is selected by the cite rule (its text cites the target figure) or by
the writer rule (it is listed in `needed_sections` of a rubric or pass-1 JSON).

Usage:

    build_brief.py expand MAIN.tex -o paper.tex
        Write one source file with every \\input and \\include expanded.

    build_brief.py build --paper paper.tex --image STEM [--figure-number N]
                         [--needed rubric.json] [--out brief.txt] [--check brief.md]
                         [--list-sections]
        Build one BRIEF. STEM is the file name of the target image as it appears
        in its \\includegraphics, with or without extension.

    build_brief.py rows --index rows/index.json [--check]
        Build the BRIEF of every row in the index. With --check, compare each with
        the text between the BRIEF START and BRIEF END markers of the row's brief
        file and exit 1 on any difference.

Choices this script makes where the spec leaves the text handling open:

- Lines that are LaTeX comments (first non-blank character is %) are not paper
  text and are dropped before anything else.
- A section is the text from one heading (\\section, \\subsection,
  \\subsubsection) to the next heading of any level. The heading command, with a
  \\label on the same line or on the line directly after it, is replaced by a
  markdown heading that carries the heading text unchanged.
- Floats are cut out: figure, table, longtable and wrap/sideways environments,
  bare \\includegraphics lines, and (pandoc sources) a block that starts with a
  bold "Figure N." or "Table N." label. A float always ends a paragraph.
- Blocks that hold only layout commands (\\phantomsection, \\vspace, \\newpage,
  \\clearpage, \\appendix) are dropped. Everything else is copied unchanged.
- A paragraph is a block of non-blank lines plus the display-equation blocks that
  directly follow it.
- The four kinds dropped by name are matched on the heading text without its
  number, on the section itself and on its parents ("2.1 ..." under "2 Results"
  is a results section). Such a section enters by paragraph only.
- The caption is its own part. It stands before the section that holds the float
  when no kept text of that section precedes the float, and after that section
  otherwise. A section is never split around the caption.
- The cite rule looks for \\ref, \\autoref, \\cref, \\Cref to the figure's label
  and for the printed number ("Figure 3", "Fig. 3", "Fig.~3").

Standard library only.
"""
import argparse
import difflib
import json
import os
import re
import sys

FLOAT_ENVS = (
    "figure", "figure*", "table", "table*", "longtable",
    "wrapfigure", "wraptable", "sidewaysfigure", "sidewaystable",
)
DROPPED_KINDS = {
    "introduction", "related work", "related works", "results",
    "discussion", "results and discussion",
}
LAYOUT_LINE = re.compile(
    r"^\s*(\\phantomsection|\\vspace\*?\{[^}]*\}|\\newpage|\\clearpage|\\appendix)\s*$"
)
HEADING_RE = re.compile(r"\\(section|subsection|subsubsection)\*?\s*\{")
BLOCK_RE = re.compile(r"[^\n]*\S[^\n]*(?:\n[^\n]*\S[^\n]*)*")
GRAPHICS_RE = re.compile(r"\\includegraphics\s*(?:\[[^\]]*\])?\s*\{([^}]*)\}")
PANDOC_CAPTION_RE = re.compile(r"^\\textbf\{(Figure|Fig\.|Table)\s*\d+[.:]")
DISPLAY_START = re.compile(
    r"^(\\\[|\$\$|\\begin\{(equation|align|gather|multline|eqnarray|displaymath)\*?\})"
)
PANDOC_DISPLAY = re.compile(r"^\\\(.*\\\)\s*(\(\d+\))?$", re.S)
LEVELS = {"section": 1, "subsection": 2, "subsubsection": 3}
ORDINALS = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth"]
START_MARK = "<!-- BRIEF START -->"
END_MARK = "<!-- BRIEF END -->"


class BriefError(Exception):
    pass


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def collapse(s):
    return re.sub(r"\s+", " ", s).strip()


def match_brace(s, i):
    """s[i] is '{'. Return the index just after its matching '}'."""
    depth = 0
    j = i
    while j < len(s):
        c = s[j]
        if c == "\\":
            j += 2
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return j + 1
        j += 1
    raise BriefError("unbalanced brace at offset %d" % i)


# ---------------------------------------------------------------- expand

INPUT_RE = re.compile(r"\\(?:input|include)\s*\{([^}]*)\}")


def expand_inputs(path, root=None, seen=frozenset()):
    """Return the text of `path` with every \\input and \\include replaced by the
    file it names. Paths are relative to the directory of the main file."""
    root = root if root is not None else os.path.dirname(path)
    real = os.path.realpath(path)
    if real in seen:
        raise BriefError("circular \\input: %s" % path)
    seen = seen | {real}

    def repl(m):
        name = m.group(1).strip()
        for cand in (name, name + ".tex"):
            p = os.path.join(root, cand)
            if os.path.isfile(p):
                return expand_inputs(p, root, seen).rstrip("\n")
        return m.group(0)

    out = []
    for line in read(path).split("\n"):
        out.append(line if line.lstrip().startswith("%") else INPUT_RE.sub(lambda m: repl(m), line))
    return "\n".join(out)


# ---------------------------------------------------------------- parsing

def blank(text, start, end):
    """Replace text[start:end] by a paragraph break and spaces. Offsets stay valid."""
    n = end - start
    fill = "\n\n" + " " * (n - 2) if n >= 2 else " " * n
    return text[:start] + fill + text[end:]


def document_body(tex):
    lines = [l for l in tex.split("\n") if not l.lstrip().startswith("%")]
    tex = "\n".join(lines)
    m = re.search(r"\\begin\{document\}", tex)
    if m:
        tex = tex[m.end():]
    m = re.search(r"\\end\{document\}", tex)
    if m:
        tex = tex[:m.start()]
    return tex


def float_env_spans(body):
    spans = []
    for m in re.finditer(r"\\begin\{([a-z]+\*?)\}", body):
        env = m.group(1)
        if env not in FLOAT_ENVS:
            continue
        if spans and m.start() < spans[-1][1]:
            continue
        end_tok = "\\end{%s}" % env
        e = body.find(end_tok, m.end())
        if e < 0:
            raise BriefError("no %s for the float at offset %d" % (end_tok, m.start()))
        spans.append((m.start(), e + len(end_tok), env))
    return spans


def stem(name):
    base = os.path.basename(name.strip())
    root, ext = os.path.splitext(base)
    return root if ext.lower() in (".png", ".pdf", ".jpg", ".jpeg", ".eps", ".svg") else base


def find_target(body, env_spans, image, figure_number):
    """Locate the target float. Returns span, caption text, label, printed number."""
    want = stem(image)
    hits = [m for m in GRAPHICS_RE.finditer(body) if stem(m.group(1)) == want]
    if not hits:
        raise BriefError("no \\includegraphics for image '%s'" % image)
    if len(hits) > 1:
        raise BriefError("image '%s' is included %d times" % (image, len(hits)))
    g = hits[0]
    for s, e, env in env_spans:
        if s <= g.start() < e:
            inner = body[s:e]
            cm = re.search(r"\\caption(\*?)\s*(?:\[[^\]]*\])?\s*\{", inner)
            if not cm:
                raise BriefError("the target float has no \\caption")
            c_end = match_brace(inner, cm.end() - 1)
            caption = inner[cm.end():c_end - 1].strip()
            lm = re.search(r"\\label\{([^}]*)\}", inner)
            label = lm.group(1) if lm else None
            number = figure_number
            if number is None:
                nm = re.match(r"(?:\\textbf\{)?\s*(?:Figure|Fig\.)\s*(\d+)", caption)
                if nm:
                    number = int(nm.group(1))
                else:
                    number = 0
                    for s2, e2, env2 in env_spans:
                        if env2.startswith("figure") and s2 <= s and re.search(r"\\caption\s*[\[{]", body[s2:e2]):
                            number += 1
            return (s, e), caption, label, number
    # pandoc source: a bare \includegraphics line, then the caption block
    line_start = body.rfind("\n", 0, g.start()) + 1
    line_end = body.find("\n", g.end())
    line_end = len(body) if line_end < 0 else line_end
    nxt = BLOCK_RE.search(body, line_end)
    if not nxt or not PANDOC_CAPTION_RE.match(nxt.group(0).strip()):
        raise BriefError("no caption block after the target \\includegraphics")
    caption = nxt.group(0).strip()
    number = figure_number
    if number is None:
        number = int(re.search(r"(\d+)", caption).group(1))
    return (line_start, nxt.end()), caption, None, number


def remove_floats(body, env_spans, target_span):
    out = body
    for s, e, _ in env_spans:
        out = blank(out, s, e)
    out = blank(out, target_span[0], target_span[1])
    for m in list(BLOCK_RE.finditer(out)):
        text = m.group(0)
        if PANDOC_CAPTION_RE.match(text.strip()):
            out = blank(out, m.start(), m.end())
    for m in list(re.finditer(r"^[ \t]*\\includegraphics[^\n]*$", out, re.M)):
        out = blank(out, m.start(), m.end())
    return out


def norm_kind(title):
    t = re.sub(r"\\[a-zA-Z]+\*?", " ", title)
    t = re.sub(r"[{}]", " ", t)
    t = collapse(t)
    t = re.sub(r"^(?:[A-Z]\.)?\d+(?:\.\d+)*\.?\s+", "", t)
    return t.lower()


def split_units(clean):
    """Cut the float-free body into units, one per heading."""
    heads = []
    for m in HEADING_RE.finditer(clean):
        end = match_brace(clean, m.end() - 1)
        title = collapse(clean[m.end():end - 1])
        # a \label on the same line or on the next line belongs to the heading
        lm = re.compile(r"[ \t]*\n?[ \t]*\\label\{[^}]*\}").match(clean, end)
        body_start = lm.end() if lm else end
        heads.append({"level": LEVELS[m.group(1)], "title": title, "start": m.start(), "body_start": body_start})
    stops = [m.start() for m in re.finditer(r"\\begin\{thebibliography\}|\\bibliography\{", clean)]
    units = []
    stack = []
    for i, h in enumerate(heads):
        end = heads[i + 1]["start"] if i + 1 < len(heads) else len(clean)
        for s in stops:
            if h["body_start"] <= s < end:
                end = s
        stack = [a for a in stack if a["level"] < h["level"]]
        kinds = [norm_kind(a["title"]) for a in stack] + [norm_kind(h["title"])]
        stack.append(h)
        units.append({
            "title": h["title"],
            "level": h["level"],
            "start": h["start"],
            "body_start": h["body_start"],
            "end": end,
            "dropped_kind": any(k in DROPPED_KINDS for k in kinds),
            "paragraphs": paragraphs(clean, h["body_start"], end),
        })
    return units


def is_display(block):
    b = block.strip()
    return bool(DISPLAY_START.match(b) or PANDOC_DISPLAY.match(b))


def paragraphs(clean, start, end):
    """Paragraphs of clean[start:end] as lists of (offset, block text)."""
    paras = []
    for m in BLOCK_RE.finditer(clean, start, end):
        text = m.group(0).strip()
        if all(LAYOUT_LINE.match(l) for l in text.split("\n")):
            continue
        if paras and is_display(text):
            paras[-1].append((m.start(), text))
        else:
            paras.append([(m.start(), text)])
    return paras


def para_text(p):
    return "\n\n".join(t for _, t in p)


def cite_patterns(label, number):
    pats = []
    if label:
        pats.append(re.compile(
            r"\\(?:ref|autoref|cref|Cref|subref)\*?\s*\{[^}]*(?<![\w:.-])%s(?![\w:.-])[^}]*\}" % re.escape(label)))
    if number:
        pats.append(re.compile(r"(?:Figures?|Figs?\.)(?:\s|~|\\,|\\ )*%d(?!\d)" % number))
    return pats


def suffix(kept, total):
    if kept is None or len(kept) == total:
        return ""
    if len(kept) == 1 and kept[0] <= len(ORDINALS):
        return " (%s paragraph)" % ORDINALS[kept[0] - 1]
    nums = [str(k) for k in kept]
    return " (paragraphs %s and %s)" % (", ".join(nums[:-1]), nums[-1])


# ---------------------------------------------------------------- build

def build(paper_path, image, figure_number=None, needed=None, list_sections=False):
    body = document_body(read(paper_path))
    env_spans = float_env_spans(body)
    target_span, caption, label, number = find_target(body, env_spans, image, figure_number)
    clean = remove_floats(body, env_spans, target_span)

    abstract = None
    am = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", clean, re.S)
    if am:
        abstract = "\n\n".join(b.group(0).strip() for b in BLOCK_RE.finditer(am.group(1)))
        clean = blank(clean, am.start(), am.end())
    units = split_units(clean)
    if abstract is None:
        for u in units:
            if norm_kind(u["title"]) == "abstract":
                abstract = "\n\n".join(para_text(p) for p in u["paragraphs"])
                units.remove(u)
                break
    if not abstract:
        raise BriefError("no abstract found")

    # cite rule
    pats = cite_patterns(label, number)
    selected = {}
    for i, u in enumerate(units):
        citing = [n + 1 for n, p in enumerate(u["paragraphs"]) if any(pt.search(para_text(p)) for pt in pats)]
        if citing:
            selected[i] = citing if u["dropped_kind"] else None

    # writer rule
    for entry in needed or []:
        want = collapse(entry["section"])
        idx = [i for i, u in enumerate(units) if u["title"] == want]
        if len(idx) != 1:
            raise BriefError("needed_sections: heading '%s' matches %d sections" % (entry["section"], len(idx)))
        i = idx[0]
        u = units[i]
        text = collapse("\n\n".join(para_text(p) for p in u["paragraphs"]))
        if collapse(entry["quote"]) not in text:
            raise BriefError("needed_sections: quote not found in '%s': %s" % (entry["section"], entry["quote"][:60]))
        paras = entry.get("paragraphs")
        if paras is None:
            if u["dropped_kind"]:
                raise BriefError("needed_sections: '%s' is dropped by name and needs paragraph numbers" % entry["section"])
            selected[i] = None
        else:
            for n in paras:
                if not 1 <= n <= len(u["paragraphs"]):
                    raise BriefError("needed_sections: '%s' has no paragraph %d" % (entry["section"], n))
            if i in selected and selected[i] is None:
                continue
            selected[i] = sorted(set(paras) | set(selected.get(i) or []))

    if list_sections:
        for i, u in enumerate(units):
            mark = "-"
            if i in selected:
                mark = "all" if selected[i] is None else ",".join(map(str, selected[i]))
            print("%-4s %d  %2d par  %s%s" % (mark, u["level"], len(u["paragraphs"]), u["title"],
                                              "  [dropped by name]" if u["dropped_kind"] else ""), file=sys.stderr)

    # assembly
    parts = [(-1.0, "## Abstract\n\n" + abstract)]
    cap_key = None
    for i, u in enumerate(units):
        if u["start"] <= target_span[0] < u["end"]:
            cap_key = float(i)
            if i in selected:
                kept = selected[i] or list(range(1, len(u["paragraphs"]) + 1))
                before = any(u["paragraphs"][n - 1][0][0] < target_span[0] for n in kept)
                cap_key = i + 0.5 if before else i - 0.5
    if cap_key is None:
        cap_key = -0.5
    parts.append((cap_key, "## Caption of the target figure (Figure %d)\n\n%s" % (number, caption)))
    for i in sorted(selected):
        u = units[i]
        kept = selected[i]
        if kept is None:
            kept = list(range(1, len(u["paragraphs"]) + 1))
        if not kept:
            continue
        text = "\n\n".join(para_text(u["paragraphs"][n - 1]) for n in kept)
        parts.append((float(i), "## %s%s\n\n%s" % (u["title"], suffix(selected[i], len(u["paragraphs"])), text)))
    parts.sort(key=lambda p: p[0])
    return "\n\n".join(t for _, t in parts) + "\n"


def frozen_brief(path):
    text = read(path)
    if START_MARK not in text or END_MARK not in text:
        raise BriefError("%s has no BRIEF START / BRIEF END markers" % path)
    return text.split(START_MARK, 1)[1].split(END_MARK, 1)[0].strip() + "\n"


def check(built, brief_path, name):
    frozen = frozen_brief(brief_path)
    if built == frozen:
        print("OK    %s: built BRIEF equals %s (%d bytes)" % (name, brief_path, len(built.encode("utf-8"))))
        return True
    print("DIFF  %s: built BRIEF differs from %s" % (name, brief_path))
    for line in difflib.unified_diff(frozen.split("\n"), built.split("\n"), "frozen", "built", lineterm="", n=1):
        print(line[:300])
    return False


def load_needed(path):
    if not path:
        return []
    data = json.loads(read(path))
    return data["needed_sections"] if isinstance(data, dict) else data


def main():
    ap = argparse.ArgumentParser(description="Build diagram-bench BRIEFs (docs/scoring_spec.md, Brief construction).")
    sub = ap.add_subparsers(dest="cmd", required=True)

    e = sub.add_parser("expand", help="expand \\input and \\include into one file")
    e.add_argument("main_tex")
    e.add_argument("-o", "--out", required=True)

    b = sub.add_parser("build", help="build one BRIEF")
    b.add_argument("--paper", required=True)
    b.add_argument("--image", required=True, help="target image file name as used in \\includegraphics")
    b.add_argument("--figure-number", type=int, default=None)
    b.add_argument("--needed", help="rubric or pass-1 JSON with needed_sections")
    b.add_argument("--out")
    b.add_argument("--check", help="brief file to compare with")
    b.add_argument("--list-sections", action="store_true")

    r = sub.add_parser("rows", help="build the BRIEF of every row in an index")
    r.add_argument("--index", required=True)
    r.add_argument("--check", action="store_true")
    r.add_argument("--out-dir")

    a = ap.parse_args()
    try:
        if a.cmd == "expand":
            with open(a.out, "w", encoding="utf-8") as f:
                f.write(expand_inputs(a.main_tex))
            return 0
        if a.cmd == "build":
            text = build(a.paper, a.image, a.figure_number, load_needed(a.needed), a.list_sections)
            if a.out:
                with open(a.out, "w", encoding="utf-8") as f:
                    f.write(text)
            ok = check(text, a.check, os.path.basename(a.paper)) if a.check else True
            if not a.out and not a.check:
                sys.stdout.write(text)
            return 0 if ok else 1
        index = json.loads(read(a.index))
        root = os.path.dirname(os.path.dirname(os.path.abspath(a.index)))
        ok = True
        for row in index["rows"]:
            p = row["paths"]
            if "paper" not in p:
                print("skipped %s: no paper source (family %s), its BRIEF is not built by this script" % (row["row_id"], row.get("family", "?")))
                continue
            text = build(os.path.join(root, p["paper"]), row["source_image"], row.get("figure_number"),
                         load_needed(os.path.join(root, p["rubric"])))
            if a.out_dir:
                os.makedirs(a.out_dir, exist_ok=True)
                with open(os.path.join(a.out_dir, row["row_id"] + ".brief.txt"), "w", encoding="utf-8") as f:
                    f.write(text)
            if a.check:
                ok = check(text, os.path.join(root, p["brief"]), row["row_id"]) and ok
            else:
                print("built %s: %d bytes" % (row["row_id"], len(text.encode("utf-8"))))
        return 0 if ok else 1
    except BriefError as err:
        print("error: %s" % err, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
