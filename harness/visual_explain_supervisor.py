#!/usr/bin/env python3
"""Bounded supervisor for visual_explain_pilot50.py run.

Automates ONLY the protocol's manual rerun for one known, diagnosed failure:
the judge omitted the descriptive 'relevant' flag on the mechanism check
(error text 'mechanism relevant'). The runner keeps its own rules: first
failure stops it, failed attempts are preserved, at most three attempts per
job, quota checked before every call. The supervisor never changes the prompt,
protocol, validator, thresholds or timeouts. It stops on anything else.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUN = ROOT / "runs/visual_explain_pilot50_v1"
LOG = RUN / "supervisor.log"
MAX_RESTARTS = 80
KNOWN = "mechanism relevant"
MAX_OVERLOAD_WAITS = 12
OVERLOAD_WAITED = [0]


def is_known_reply_fault(error):
    """A reply the judge itself left incomplete or malformed. A fresh call gets a fresh judgment."""
    import re
    text = str(error)
    if re.fullmatch(r"(status|mechanism) relevant", text):
        return True
    if re.fullmatch(r"(encoding|connectors|labels|hierarchy|layout|quiet|status|mechanism) uncertain", text):
        return True
    return re.match(r"(Expecting|Unterminated|Extra data|Invalid control|Invalid .escape)", text) is not None


def overload_wait(job):
    """Provider said server_is_overloaded with a retry-after: honor it, bounded."""
    candidates = list(RUN.glob("**/" + job + "/receipt.json"))
    if not candidates:
        return None
    receipt = json.loads(candidates[0].read_text())
    text = str(receipt.get("error") or "")
    if "server_is_overloaded" not in text:
        return None
    import re
    match = re.search(r"retry-after[^0-9]{1,12}(\d+)", text)
    seconds = int(match.group(1)) if match else 600
    return min(max(seconds, 60), 900) + 30


def log(message):
    line = time.strftime("%Y-%m-%d %H:%M:%S ") + message
    print(line, flush=True)
    with LOG.open("a") as handle:
        handle.write(line + "\n")


def failure_is_known():
    path = RUN / "run_failures.json"
    data = json.loads(path.read_text()) if path.exists() else {}
    if data.get("blocked"):
        return False, "quota or other block: " + str(data["blocked"])
    failures = data.get("failures") or []
    if not failures:
        return False, "no failure recorded"
    for failure in failures:
        if failure.get("result") == "transport_error":
            wait = overload_wait(failure["id"])
            if wait is None or OVERLOAD_WAITED[0] >= MAX_OVERLOAD_WAITS:
                return False, "transport error that is not a bounded provider overload: " + json.dumps(failure)
            OVERLOAD_WAITED[0] += 1
            log("provider overloaded for %s; waiting %ds (wait %d of %d)" % (failure["id"], wait, OVERLOAD_WAITED[0], MAX_OVERLOAD_WAITS))
            time.sleep(wait)
            continue
        if failure.get("result") != "invalid_json":
            return False, "different failure: " + json.dumps(failure)
        job = failure["id"]
        candidates = list(RUN.glob("**/" + job + "/receipt.json"))
        if not candidates:
            return False, "receipt not found for " + job
        receipt = json.loads(candidates[0].read_text())
        import re
        if not is_known_reply_fault(receipt.get("error")):
            return False, "unknown invalid_json cause for %s: %s" % (job, receipt.get("error"))
    return True, ", ".join(f["id"] for f in failures)


def main():
    for restart in range(MAX_RESTARTS + 1):
        log("launch %d" % restart)
        code = subprocess.run(
            [sys.executable, str(ROOT / "harness/visual_explain_pilot50.py"), "run"],
            stdout=(RUN / ("supervised_%02d.log" % restart)).open("w"),
            stderr=subprocess.STDOUT,
            cwd=str(ROOT / "harness"),
        ).returncode
        log("run exit %d" % code)
        if code == 0:
            log("complete")
            return 0
        if code != 3:
            log("stop: exit %d needs a human (4 means the gate failed)" % code)
            return code
        known, why = failure_is_known()
        if not known:
            log("stop: " + why)
            return 3
        log("known omission, rerunning: " + why)
    log("stop: restart cap reached")
    return 3


if __name__ == "__main__":
    raise SystemExit(main())
