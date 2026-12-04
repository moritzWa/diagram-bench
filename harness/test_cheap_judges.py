import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import compare_cheap_judges as C


class CheapJudgePilot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = json.loads((C.RUN / 'index.json').read_text())['rows']

    def test_fixed_call_budget(self):
        plan = list(C.jobs(self.rows))
        self.assertEqual(len(plan), 30)
        self.assertEqual(len({(m, r['row_id'], v) for m, r, v in plan}), 30)
        for model in C.MODELS:
            selected = [v for m, r, v in plan if m == model]
            self.assertEqual(selected.count('base'), 10)
            self.assertEqual(selected.count('swap'), 2)
            self.assertEqual(selected.count('repeat'), 1)
            self.assertEqual(selected.count('positive'), 2)

    def test_quota_guard(self):
        base = {'status': 200, 'seven_day': {'utilization': 84}, 'five_hour': None}
        self.assertTrue(C.account_ready(base))
        self.assertFalse(C.account_ready({**base, 'seven_day': {'utilization': 85}}))
        self.assertFalse(C.account_ready({**base, 'five_hour': {'utilization': 100}}))
        self.assertFalse(C.account_ready({'status': 401}))
        self.assertFalse(C.account_ready({**base, 'seven_day': None}))

    def test_reversal_and_repeat_use_same_images(self):
        row = next(r for r in self.rows if r['row_id'] == C.REVIEWED)
        system, prompt, images = C.request(row, 'base')
        alt_system, alt_prompt, alt_images = C.request(row, 'swap')
        self.assertEqual(system, alt_system)
        self.assertNotEqual(prompt, alt_prompt)
        self.assertEqual(images, list(reversed(alt_images)))
        self.assertEqual((system, prompt, images), C.request(row, 'repeat'))

    def test_positive_controls_use_existing_identical_reference(self):
        for row in self.rows:
            if row['row_id'] in C.POSITIVES:
                _, prompt, images = C.request(row, 'positive')
                self.assertNotEqual(images[0], images[1])
                self.assertEqual(images[0].read_bytes(), images[1].read_bytes())
                self.assertIn('Reference: image A. Candidate: image B.', prompt)

    def test_targets_do_not_include_previous_scores_or_model_names(self):
        row = self.rows[0]
        system, prompt, images = C.request(row, 'base')
        self.assertNotIn('27.22', prompt)
        self.assertNotIn('gpt-6.1-sol', system + prompt)
        self.assertNotIn('claude-haiku', system + prompt)
        self.assertTrue(all('gpt-6.1-sol' not in str(p) for p in images))

    def test_stale_receipt_never_calls_provider(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / C.MODELS[0] / self.rows[0]['row_id'] / 'base/receipt.json'
            C.save(path, {'status': 'ok', 'input_sha256': 'incorrect'})
            with patch.object(C, 'OUT', root), patch.object(C, 'quota', side_effect=AssertionError('unexpected model path')):
                with self.assertRaisesRegex(RuntimeError, 'versioned comparison'):
                    C.assess(C.MODELS[0], self.rows[0], 'base')

    def test_only_inspected_sleep_errors_are_skippable(self):
        r = {'status': 'error', 'usage': {'error': 'The computer slept for 3 minutes; reconnecting.'}}
        self.assertTrue(C.inspected_sleep_failure(r))
        self.assertFalse(C.inspected_sleep_failure({'status': 'error', 'usage': {'error': 'wrong model'}}))
        self.assertFalse(C.inspected_sleep_failure({'status': 'ok', 'usage': r['usage']}))

    def test_reconnection_turns_debit_budget(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            C.save(root / 'model/row/base/receipt.json', {'status': 'error', 'usage': {'assistant_models': ['haiku', 'haiku']}})
            C.save(root / 'model/other/base/receipt.json', {'status': 'ok', 'usage': {'assistant_models': ['haiku']}})
            with patch.object(C, 'OUT', root):
                self.assertEqual(C.observed_attempt_units(), 3)


if __name__ == '__main__':
    unittest.main()
