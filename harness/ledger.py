#!/usr/bin/env python3
"""Append-only ledger of every OpenRouter request the harness makes (runs/ledger.jsonl). Standard library only.

usage: ledger.py summary [--ledger path] [--since ISO] [--tag t]    cost by purpose, model, row, judge role, effort
       ledger.py reconcile [--ledger path] [--dry-run]              fetch the cost of calls that started but never reported usage
       ledger.py import-legacy                                      add the usage already stored in runs/A* json files (first run) as runs/ledger_legacy.jsonl
       ledger.py total                                              one number: dollars in the ledger
       ledger.py --self-test

Events, one JSON object per line:
  start  {call, purpose, model, row, sample, role, judge, max_tokens, effort, tag}   written when the request is sent
  id     {call, gen_id}                                                              the generation id from the first stream chunk or the response
  end    {call, status, usage, cost, cached_tokens, finish_reason, seconds, error}  written when the request returns or fails
  recon  {call, gen_id, cost, ...}                                                   written by `reconcile` from GET /api/v1/generation?id=...
A call that was killed or timed out has start and id but no end: it still bills, and `reconcile` fills its cost.
"""
import argparse, fcntl, json, os, sys, tempfile, threading, time, urllib.error, urllib.request, uuid
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEDGER = Path(os.environ.get("DIAGRAM_BENCH_LEDGER") or ROOT / "runs/ledger.jsonl")
LEGACY = ROOT / "runs/ledger_legacy.jsonl"
GEN_URL = "https://openrouter.ai/api/v1/generation?id="
_lock = threading.Lock()


def _append(rec, path=None):
    path = Path(path or LEDGER)
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps({"t": round(time.time(), 2), **rec}, ensure_ascii=False) + "\n"
    with _lock, open(path, "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.write(line)  # one write call under an exclusive lock: lines from many threads and processes never interleave
        f.flush()
        fcntl.flock(f, fcntl.LOCK_UN)


class Call:
    """One HTTP request to OpenRouter. Create it just before sending; call got_id() on the first chunk; call end() when done."""

    def __init__(self, **meta):
        self.id = "c" + uuid.uuid4().hex[:12]
        self.gen_id, self.t0, self.ended = None, time.time(), False
        _append({"event": "start", "call": self.id, **meta})

    def got_id(self, gen_id):
        if gen_id and not self.gen_id:
            self.gen_id = gen_id
            _append({"event": "id", "call": self.id, "gen_id": gen_id})

    def end(self, usage=None, finish_reason=None, status="ok", error=None):
        if self.ended:
            return
        self.ended = True
        usage = usage or {}
        cached = (usage.get("prompt_tokens_details") or {}).get("cached_tokens")
        _append({"event": "end", "call": self.id, "gen_id": self.gen_id, "status": status, "usage": usage or None, "cost": usage.get("cost"),
                 "cached_tokens": cached, "finish_reason": finish_reason, "seconds": round(time.time() - self.t0, 1),
                 "error": (str(error)[:300] if error else None)})


def load(path=None):
    """{call: merged record} from start, id, end and recon events."""
    calls = {}
    p = Path(path or LEDGER)
    if not p.exists():
        return calls
    for line in p.read_text().splitlines():
        if not line.strip():
            continue
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        c = calls.setdefault(e["call"], {"call": e["call"]})
        ev = e.pop("event")
        if ev == "start":
            c.update(e)
        elif ev == "id":
            c["gen_id"] = e["gen_id"]
        elif ev == "end":
            c["end"] = e
            c["gen_id"] = c.get("gen_id") or e.get("gen_id")
        elif ev == "recon":
            c["recon"] = e
    return calls


def call_cost(c):
    """Dollars of one call: reported usage first, then the reconciled generation record, else None."""
    e = c.get("end") or {}
    if e.get("cost") is not None:
        return e["cost"]
    return (c.get("recon") or {}).get("cost")


def unresolved(calls):
    return [c for c in calls.values() if c.get("gen_id") and call_cost(c) is None and "recon" not in c]


def fetch_generation(gen_id, key, tries=6):
    req = urllib.request.Request(GEN_URL + gen_id, headers={"Authorization": f"Bearer {key}"})
    for k in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r).get("data")
        except urllib.error.HTTPError as e:
            if e.code != 404:  # 404: the record is not there yet
                return {"error": f"HTTP {e.code}"}
        except Exception as e:
            return {"error": repr(e)[:200]}
        time.sleep(3 * (k + 1))
    return {"error": "not found after retries"}


def reconcile(path=None, dry=False):
    calls = load(path)
    todo = unresolved(calls)
    never = [c for c in calls.values() if not c.get("gen_id") and "end" not in c]
    print(f"{len(calls)} calls, {len(todo)} with a generation id and no cost, {len(never)} started with no id and no end (cannot be looked up)")
    if dry or not todo:
        return
    key = os.environ["OPENROUTER_API_KEY"]
    for c in todo:
        d = fetch_generation(c["gen_id"], key)
        if not d or "error" in d:
            print(f"  {c['call']} {c['gen_id']}: {d}")
            continue
        rec = {"event": "recon", "call": c["call"], "gen_id": c["gen_id"], "cost": d.get("total_cost"), "cache_discount": d.get("cache_discount"),
               "tokens_prompt": d.get("native_tokens_prompt") or d.get("tokens_prompt"),
               "tokens_completion": d.get("native_tokens_completion") or d.get("tokens_completion"),
               "tokens_reasoning": d.get("native_tokens_reasoning"), "tokens_cached": d.get("native_tokens_cached"),
               "finish_reason": d.get("finish_reason") or d.get("native_finish_reason"), "generation_time_ms": d.get("generation_time")}
        _append(rec, path)
        print(f"  {c['call']} {c['gen_id']}: cost={rec['cost']} completion_tokens={rec['tokens_completion']}")


# ---------------------------------------------------------------- summary

def tokens(c):
    u = (c.get("end") or {}).get("usage") or {}
    r = c.get("recon") or {}
    comp = u.get("completion_tokens", r.get("tokens_completion")) or 0
    reas = (u.get("completion_tokens_details") or {}).get("reasoning_tokens", r.get("tokens_reasoning")) or 0
    return u.get("prompt_tokens", r.get("tokens_prompt")) or 0, comp, reas


def summary(paths, since=None, tag=None):
    calls = {}
    for p in paths:
        calls.update(load(p))
    rows = [c for c in calls.values() if (not since or (c.get("t") if isinstance(c.get("t"), (int, float)) else 0) >= float(since)) and (not tag or c.get("tag") == tag)]
    total = sum(call_cost(c) or 0 for c in rows)
    unk = [c for c in rows if call_cost(c) is None]
    print(f"{len(rows)} calls, ${total:.4f} total, {len(unk)} calls with unknown cost")
    for title, key in (("purpose", lambda c: c.get("purpose")), ("model", lambda c: c.get("model")), ("row", lambda c: c.get("row")),
                       ("judge role", lambda c: f"{c.get('role')}/{c.get('judge')}" if c.get("role") else None), ("effort", lambda c: c.get("effort"))):
        agg = defaultdict(lambda: [0, 0.0, 0, 0, 0])
        for c in rows:
            k = key(c)
            if k is None:
                continue
            a = agg[k]
            pt, ct, rt = tokens(c)
            a[0] += 1; a[1] += call_cost(c) or 0; a[2] += pt; a[3] += ct; a[4] += rt
        if not agg:
            continue
        print(f"\nby {title}:\n  {'':<42}{'calls':>6}{'$':>9}{'$/call':>8}{'in tok':>10}{'out tok':>10}{'think%':>7}")
        for k, a in sorted(agg.items(), key=lambda kv: -kv[1][1]):
            print(f"  {str(k):<42}{a[0]:>6}{a[1]:>9.3f}{a[1] / a[0]:>8.3f}{a[2] // a[0]:>10}{a[3] // a[0]:>10}{(100 * a[4] / a[3] if a[3] else 0):>7.0f}")
    return rows, total


def import_legacy():
    """Usage stored in the first run's files becomes end-only records. It cannot include calls that were never written to a file."""
    n, out = 0, []
    for gen in sorted((ROOT / "runs").glob("A*/*/*/s*.json")):
        if gen.name.count(".") != 1 or "original" in gen.parts:
            continue
        d = json.load(open(gen))
        if d.get("usage") is None and not d.get("error"):
            continue
        out.append({"event": "start", "call": "L" + gen.parts[-4] + "|" + "/".join(gen.parts[-3:]), "purpose": "generate", "model": d.get("slug"),
                    "row": d.get("row"), "sample": d.get("sample"), "effort": "high", "tag": "legacy:" + gen.parts[-4]})
        out.append({"event": "end", "call": out[-1]["call"], "status": "ok" if d.get("format_status") != "api_error" else "error", "usage": d.get("usage"),
                    "cost": (d.get("usage") or {}).get("cost"), "finish_reason": d.get("finish_reason"), "seconds": d.get("seconds")})
        n += 1
    for jf in sorted((ROOT / "runs").glob("A*/*/*/s*.judge_*.json")):
        d = json.load(open(jf))
        role = d.get("role")
        for k, att in enumerate(d.get("attempts") or []):
            cid = f"L{jf.parts[-4]}|{'/'.join(jf.parts[-3:])}|{k}"
            out.append({"event": "start", "call": cid, "purpose": "judge", "model": d.get("slug"), "row": d.get("row"), "sample": d.get("sample"),
                        "role": role, "judge": d.get("judge"), "effort": "medium", "tag": "legacy:" + jf.parts[-4], "candidate_model": d.get("model")})
            out.append({"event": "end", "call": cid, "status": "ok" if not att.get("error") else "error", "usage": att.get("usage"),
                        "cost": (att.get("usage") or {}).get("cost"), "finish_reason": att.get("finish_reason"), "seconds": d.get("seconds")})
            n += 1
    LEGACY.write_text("".join(json.dumps({"t": "legacy", **e}) + "\n" for e in out))
    print(f"{n} legacy calls written to {LEGACY}")


def self_test():
    global LEDGER
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "l.jsonl"
        LEDGER = p
        a = Call(purpose="generate", model="m/x", row="r", sample=1, effort="low")
        a.got_id("gen-1")
        a.end({"cost": 0.5, "completion_tokens": 10, "completion_tokens_details": {"reasoning_tokens": 4}, "prompt_tokens_details": {"cached_tokens": 3}}, "stop")
        b = Call(purpose="judge", model="m/y", row="r", role="flaws", judge="j")
        b.got_id("gen-2")  # killed: no end
        c = Call(purpose="judge", model="m/y")  # failed before an id
        c.end(None, None, "error", "boom")
        calls = load(p)
        assert call_cost(calls[a.id]) == 0.5 and calls[a.id]["end"]["cached_tokens"] == 3
        assert [x["call"] for x in unresolved(calls)] == [b.id]
        _append({"event": "recon", "call": b.id, "gen_id": "gen-2", "cost": 0.25}, p)
        calls = load(p)
        assert call_cost(calls[b.id]) == 0.25 and not unresolved(calls)
        rows, total = summary([p])
        assert abs(total - 0.75) < 1e-9 and len(rows) == 3
    print("self-test ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", nargs="?", choices=["summary", "reconcile", "import-legacy", "total"])
    ap.add_argument("--ledger"); ap.add_argument("--since", help="unix time"); ap.add_argument("--tag"); ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--with-legacy", action="store_true"); ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    path = a.ledger or LEDGER
    if a.cmd == "reconcile":
        reconcile(path, a.dry_run)
    elif a.cmd == "import-legacy":
        import_legacy()
    elif a.cmd == "total":
        print(f"{sum(call_cost(c) or 0 for c in load(path).values()):.4f}")
    else:
        summary([path] + ([LEGACY] if a.with_legacy else []), a.since, a.tag)


if __name__ == "__main__":
    sys.exit(main())
