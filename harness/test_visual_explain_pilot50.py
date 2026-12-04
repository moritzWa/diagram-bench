import contextlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from PIL import Image
import visual_explain_pilot50 as V

CHECKS = V.CHECKS


def reply(ratings, relevant=True, uncertain=False, clarity=None):
    crit = {}
    for key in CHECKS:
        rating = ratings.get(key, ratings.get("*", "yes"))
        item = {"rating": rating, "evidence": "Visible observation at the top left of the image.", "gap": "" if rating == "yes" else "A material communication gap remains.", "uncertain": uncertain}
        if key in V.CONDITIONAL:
            item["relevant"] = relevant
        crit[key] = item
    return json.dumps({"criteria": crit, "clarity_observations": clarity or []})


class World(unittest.TestCase):
    """Synthetic plan, manifest and fake judge. No network, no subprocess."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        V.OUT = self.tmp / "out"
        V.PROTOCOL = self.tmp / "protocol.md"
        V.PROTOCOL.write_text("protocol text")
        V.FACTS_PATH = self.tmp / "facts.json"
        self.calls = []
        self.fail_on = None
        self.blocked = False
        self.ratings = {}
        self.relevant = {}
        figs = ["figA", "figB"] + [p["figure_id"] for p in V.CAL_PAIRS]
        V.FACTS_PATH.write_text(json.dumps({f: [{"fact": "Fact one of " + f, "in_paper_text": True}, {"fact": "Fact two", "in_paper_text": False}] for f in figs}))
        self.n = 0
        self.manifest = {"independent_validation": False, "gate_rules": V.GATE_RULES, "pairs": []}
        for pair in V.CAL_PAIRS:
            entry = {k: v for k, v in pair.items() if k not in ("better", "worse")}
            for role in ("better", "worse"):
                entry[role] = self.image("cal_" + pair["id"] + "_" + role)
            self.manifest["pairs"].append(entry)
        self.inputs = {}
        for i, (fig, cand) in enumerate([("figA", "original"), ("figA", "m1"), ("figB", "original"), ("figB", "m1")]):
            name = "drawing%04d" % (i + 1)
            info = self.image("full_x%d" % i)
            self.inputs[name] = {"figure_id": fig, "candidate": cand, "image": info["image"], "image_sha256": info["image_sha256"]}
        V.system_path("v1").parent.mkdir(parents=True)
        V.system_path("v1").write_text(V.SYSTEM_V1)
        V.save(V.OUT / "calibration_manifest.json", self.manifest)
        V.save(V.OUT / "plan.json", {"jobs": V.make_jobs(self.inputs, "full"), "inputs": self.inputs, "call_count": 8, "prompt_v1_sha256": V.sha(V.SYSTEM_V1),
                                     "protocol_sha256_at_prepare": V.sha(V.PROTOCOL)})
        V.save(V.OUT / "state.json", {"status": "prepared", "prompt_version": "v1", "revisions_used": 0, "frozen": None, "gate": None, "history": []})
        V.quota_check = self.quota
        V.invoke_model = self.invoke
        V.subprocess.Popen = self.no_subprocess

    def image(self, name):
        path = V.OUT / "_img" / (name + ".png")
        path.parent.mkdir(parents=True, exist_ok=True)
        self.n += 1
        Image.new("RGB", (8, 8), (self.n, 2 * self.n % 256, 7)).save(path)
        return {"image": str(path), "image_sha256": V.sha(path), "source": name}

    def no_subprocess(self, *a, **k):
        raise AssertionError("no subprocess allowed in tests")

    def quota(self):
        if self.blocked:
            raise V.Blocked("ChatGPT quota unavailable or >=85%")

    def invoke(self, job, folder):
        self.calls.append(job["id"])
        if self.fail_on and len(self.calls) == self.fail_on:
            return 2, "boom", False
        name = Path(job["image"]).stem
        ratings = self.ratings.get(name, {"*": "partly"})
        (folder / "reply.txt").write_text(reply(ratings, relevant=self.relevant.get(job["figure_id"], True)))
        V.save(folder / "reply.usage.json", {"assistant_models": ["openai/gpt-6.2-astra"]})
        return 0, "", False

    def gate_ratings(self, reproduce=True, break_pair=None):
        for pair in self.manifest["pairs"]:
            good, bad = ("yes", "no") if reproduce else ("partly", "partly")
            if pair["id"] == break_pair:
                good, bad = "no", "yes"
            self.ratings[Path(pair["better"]["image"]).stem] = {"*": good}
            self.ratings[Path(pair["worse"]["image"]).stem] = {"*": bad}

    def run_quiet(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return V.run()


class ParseAndScore(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(set(V.parse(reply({}))["criteria"]), set(CHECKS))

    def test_rejects_na_and_unknown_rating(self):
        with self.assertRaises(AssertionError):
            V.parse(reply({"mechanism": "na"}))

    def test_requires_gap_when_not_yes(self):
        data = json.loads(reply({"labels": "partly"}))
        data["criteria"]["labels"]["gap"] = ""
        with self.assertRaises(AssertionError):
            V.parse(json.dumps(data))

    def test_requires_relevant_flag_on_conditional_checks(self):
        data = json.loads(reply({}))
        del data["criteria"]["status"]["relevant"]
        with self.assertRaises(AssertionError):
            V.parse(json.dumps(data))

    def test_missing_check_and_bad_uncertain(self):
        data = json.loads(reply({}))
        data["criteria"]["quiet"]["uncertain"] = "no"
        with self.assertRaises(AssertionError):
            V.parse(json.dumps(data))
        data = json.loads(reply({}))
        del data["criteria"]["hierarchy"]
        with self.assertRaises(AssertionError):
            V.parse(json.dumps(data))

    def test_json_inside_prose_and_fence(self):
        self.assertIn("criteria", V.parse("sure:\n```json\n" + reply({}) + "\n```"))

    def test_scoring_mean_over_applicable(self):
        reports = [V.parse(reply({"mechanism": "no", "status": "no", "encoding": "partly"}, relevant=False))] * 2
        applicable = V.applicable_checks(reports)
        self.assertEqual(applicable, set(V.CORE))
        self.assertAlmostEqual(V.pass_score(reports[0], applicable), (0.5 + 5) / 6)
        self.assertAlmostEqual(V.all8_score(reports[0]), (0.5 + 5 - 0 + 0) / 8 + 0 - 0, places=6) if False else None
        self.assertAlmostEqual(V.all8_score(reports[0]), 5.5 / 8)

    def test_applicability_majority_and_tie(self):
        yes, no = V.parse(reply({}, relevant=True)), V.parse(reply({}, relevant=False))
        self.assertIn("mechanism", V.applicable_checks([yes, yes, no]))
        self.assertIn("mechanism", V.applicable_checks([yes, no]))
        self.assertNotIn("mechanism", V.applicable_checks([yes, no, no]))

    def test_score_group_needs_both_passes(self):
        one = {1: V.parse(reply({}))}
        self.assertIsNone(V.score_group(one, set(V.CORE)))
        both = {1: V.parse(reply({"*": "yes"})), 2: V.parse(reply({"*": "partly"}, uncertain=True))}
        got = V.score_group(both, set(V.CHECKS))
        self.assertEqual(got["pass_scores"], [1.0, 0.5])
        self.assertEqual(got["mean_score"], 0.75)
        self.assertEqual(got["uncertain_checks"], 8)
        self.assertEqual(got["criteria_means"]["encoding"], 0.75)


class Pipeline(World):
    def test_gate_passes_freezes_and_scores_full_run(self):
        self.gate_ratings(True)
        self.assertEqual(self.run_quiet(), 0)
        st = V.state()
        self.assertEqual(st["status"], "complete")
        self.assertEqual(st["frozen"]["prompt_version"], "v1")
        self.assertEqual(len(self.calls), 32 + 8)
        self.assertTrue((V.OUT / "frozen.json").exists())
        gate = V.load(V.OUT / "calibration/v1/gate.json")
        self.assertEqual(gate["status"], "passed")
        self.assertTrue(all(r["reproduced"] is None for r in gate["pairs"] if r["tier"] == "diagnostic"))

    def test_scores_json_schema(self):
        self.gate_ratings(True)
        self.run_quiet()
        data = V.load(V.OUT / "scores.json")
        self.assertEqual(set(data), {"protocol_sha256", "gate", "drawings"})
        self.assertEqual(data["protocol_sha256"], V.sha(V.PROTOCOL))
        self.assertEqual(set(data["gate"]), {"status", "details"})
        self.assertEqual(data["gate"]["status"], "passed")
        self.assertEqual(set(data["drawings"]), set(self.inputs))
        for name, d in data["drawings"].items():
            self.assertEqual(set(d), {"candidate", "figure_id", "pass_scores", "mean_score", "criteria_means", "uncertain_checks"})
            self.assertEqual(d["candidate"], self.inputs[name]["candidate"])
            self.assertEqual(len(d["pass_scores"]), 2)
            self.assertTrue(all(0 <= s <= 1 for s in d["pass_scores"] + [d["mean_score"]]))
            self.assertAlmostEqual(d["mean_score"], sum(d["pass_scores"]) / 2)
            self.assertTrue(set(d["criteria_means"]) <= set(CHECKS))
            self.assertTrue(isinstance(d["uncertain_checks"], int))
        self.assertNotIn("combined", json.dumps(data).lower())

    def test_not_applicable_checks_are_omitted_not_zero(self):
        self.gate_ratings(True)
        self.relevant["figB"] = False
        self.run_quiet()
        d = V.load(V.OUT / "scores.json")["drawings"]
        self.assertNotIn("mechanism", d["drawing0003"]["criteria_means"])
        self.assertIn("mechanism", d["drawing0001"]["criteria_means"])

    def test_gate_failure_stops_before_full_run_and_scores_empty(self):
        self.gate_ratings(False)
        self.assertEqual(self.run_quiet(), 4)
        self.assertEqual(len(self.calls), 32)
        self.assertEqual(V.state()["status"], "gate_failed_needs_revision")
        data = V.load(V.OUT / "scores.json")
        self.assertEqual(data["drawings"], {})
        self.assertEqual(data["gate"]["status"], "failed")

    def test_single_reversed_strict_pair_fails_gate(self):
        self.gate_ratings(True, break_pair="ssd")
        self.assertEqual(self.run_quiet(), 4)
        gate = V.load(V.OUT / "calibration/v1/gate.json")
        self.assertEqual(gate["status"], "failed")
        self.assertFalse(next(r for r in gate["pairs"] if r["pair"] == "ssd")["reproduced"])

    def test_diagnostic_pairs_never_gate(self):
        self.gate_ratings(True)
        for pair in self.manifest["pairs"]:
            if pair["tier"] == "diagnostic":
                self.ratings[Path(pair["better"]["image"]).stem] = {"*": "no"}
                self.ratings[Path(pair["worse"]["image"]).stem] = {"*": "yes"}
        self.assertEqual(self.run_quiet(), 0)

    def test_small_margin_fails_strict_threshold(self):
        self.gate_ratings(True)
        pair = self.manifest["pairs"][0]
        self.ratings[Path(pair["better"]["image"]).stem] = {"*": "yes", "quiet": "partly"}
        self.ratings[Path(pair["worse"]["image"]).stem] = {"*": "yes"}
        self.assertEqual(self.run_quiet(), 4)

    def test_one_revision_then_final(self):
        self.gate_ratings(False)
        self.run_quiet()
        new = self.tmp / "v2.txt"
        new.write_text(V.SYSTEM_V1 + "\nExtra sentence.")
        with self.assertRaises(SystemExit):
            V.revise(str(new), "short")
        with contextlib.redirect_stdout(io.StringIO()):
            V.revise(str(new), "The judge rated sparse redraws equal because of reason X.")
        rev = V.load(V.OUT / "prompt_revision.json")
        self.assertIn("+Extra sentence.", rev["diff"])
        self.assertEqual(V.state()["prompt_version"], "v2")
        self.assertEqual(self.run_quiet(), 4)
        self.assertEqual(V.state()["status"], "gate_failed_final")
        self.assertEqual(len(self.calls), 64)
        self.assertTrue((V.OUT / "calibration/v1/jobs").exists() and (V.OUT / "calibration/v2/jobs").exists())
        with self.assertRaises(SystemExit):
            V.revise(str(new), "A second revision is not permitted at all.")
        self.assertEqual(self.run_quiet(), 4)
        self.assertEqual(len(self.calls), 64)

    def test_revision_then_pass_freezes_v2_and_runs_full(self):
        self.gate_ratings(False)
        self.run_quiet()
        new = self.tmp / "v2.txt"
        new.write_text(V.SYSTEM_V1 + "\nExtra sentence.")
        with contextlib.redirect_stdout(io.StringIO()):
            V.revise(str(new), "The judge rated sparse redraws equal because of reason X.")
        self.gate_ratings(True)
        self.assertEqual(self.run_quiet(), 0)
        self.assertEqual(V.state()["frozen"]["prompt_version"], "v2")
        receipt = V.load(V.job_folder({"set": "full", "id": "drawing0001__vx1"}, "v2") / "receipt.json")
        self.assertEqual(receipt["prompt_version"], "v2")

    def test_revise_refused_without_failed_gate(self):
        new = self.tmp / "v2.txt"
        new.write_text("x" * 50)
        with self.assertRaises(SystemExit):
            V.revise(str(new), "Not allowed because no gate has failed yet.")

    def test_failure_stops_run_preserves_attempt_and_resumes(self):
        self.gate_ratings(True)
        self.fail_on = 5
        self.assertEqual(self.run_quiet(), 3)
        st = V.state()
        self.assertEqual(st["status"], "stopped_failure")
        done_before = len(self.calls)
        self.assertLessEqual(done_before, 5 + V.PARALLEL)
        failed = [j for j in V.calibration_jobs(self.manifest) if (V.job_folder(j, "v1") / "receipt.json").exists()
                  and V.load(V.job_folder(j, "v1") / "receipt.json")["status"] == "error"]
        self.assertEqual(len(failed), 1)
        self.fail_on = None
        self.assertEqual(self.run_quiet(), 0)
        folder = V.job_folder(failed[0], "v1")
        self.assertEqual(len(list((folder / "attempts").glob("attempt_*"))), 1)
        self.assertTrue((folder / "report.json").exists())
        self.assertEqual(len(set(self.calls)), 40)
        completed_first = [c for c in self.calls[:done_before]]
        self.assertEqual(sum(c == failed[0]["id"] for c in self.calls), 2)
        self.assertLessEqual(len(self.calls) - len(set(self.calls)), 1)
        self.assertEqual(len(completed_first), done_before)

    def test_resume_skips_saved_reports_without_new_calls(self):
        self.gate_ratings(True)
        self.run_quiet()
        n = len(self.calls)
        V.save_state(V.state(), "full_running")
        self.run_quiet()
        self.assertEqual(len(self.calls), n)

    def test_quota_block_stops_cleanly_without_calls_or_attempts(self):
        self.gate_ratings(True)
        self.blocked = True
        self.assertEqual(self.run_quiet(), 3)
        self.assertEqual(self.calls, [])
        self.assertEqual(V.state()["status"], "blocked_quota")
        self.assertFalse(list(V.OUT.rglob("attempt_*")))
        self.blocked = False
        self.assertEqual(self.run_quiet(), 0)

    def test_invalid_json_is_failure_kept_and_not_scored(self):
        self.gate_ratings(True)
        original = self.invoke

        target = V.calibration_jobs(self.manifest)[2]["id"]

        def bad(job, folder):
            code = original(job, folder)
            if job["id"] == target:
                (folder / "reply.txt").write_text("not json")
            return code
        V.invoke_model = bad
        self.assertEqual(self.run_quiet(), 3)
        bad_jobs = [j for j in V.calibration_jobs(self.manifest) if V.load(V.job_folder(j, "v1") / "receipt.json", {}).get("status") == "invalid_json"]
        self.assertEqual(len(bad_jobs), 1)
        self.assertEqual((V.job_folder(bad_jobs[0], "v1") / "reply.txt").read_text(), "not json")
        self.assertFalse((V.job_folder(bad_jobs[0], "v1") / "report.json").exists())

    def test_model_mismatch_is_failure(self):
        self.gate_ratings(True)
        original = self.invoke

        def other(job, folder):
            code = original(job, folder)
            V.save(folder / "reply.usage.json", {"assistant_models": ["openai/gpt-6-luna"]})
            return code
        V.invoke_model = other
        self.assertEqual(self.run_quiet(), 3)
        self.assertEqual(V.state()["status"], "stopped_failure")

    def test_changed_image_is_refused(self):
        self.gate_ratings(True)
        job = V.calibration_jobs(self.manifest)[0]
        Image.new("RGB", (8, 8), (250, 250, 250)).save(job["image"])
        self.assertEqual(V.one(job, "v1", json.loads(V.FACTS_PATH.read_text())), "image_hash_mismatch")

    def test_prompt_contains_facts_only_no_identity(self):
        self.gate_ratings(True)
        self.run_quiet()
        folder = V.job_folder({"set": "full", "id": "drawing0002__vx1"}, "v1")
        text = (folder / "prompt.txt").read_text()
        self.assertTrue(text.startswith("SUBJECT FACTS:\n1. Fact one of figA"))
        for word in ("m1", "original", "drawing", "candidate"):
            self.assertNotIn(word, text)
            self.assertNotIn(word, Path(self.inputs["drawing0002"]["image"]).name)

    def test_summarize_never_writes_zero_for_missing(self):
        self.gate_ratings(True)
        self.fail_on = 36
        self.run_quiet()
        data = V.load(V.OUT / "scores.json")
        self.assertLess(len(data["drawings"]), 4)
        for d in data["drawings"].values():
            self.assertGreater(d["mean_score"], 0)


if __name__ == "__main__":
    unittest.main()
