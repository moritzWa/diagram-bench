import copy
import unittest
import tempfile
import hashlib
from pathlib import Path
import visual_richness as V


def report(coverage, retention=4, uncertain=False):
    return {'version': V.VERSION, 'coverage_level': coverage, 'reference_retention_level': retention,
            'visible_evidence': ['Top panels are predominantly text cards joined by arrows.'],
            'missing_visual_explanation': ['Physical transformations are named rather than visibly depicted.'], 'uncertain': uncertain}


class StrictRichness(unittest.TestCase):
    def setUp(self):
        self.base = {'status': 'scored_flaws_only', 'graded_score': 100.0, 'flawless_pass': True,
                     'flawless_pass_any': True, 'integrity_violation': False}

    def test_perfect_facts_cannot_rescue_boxes_or_token_icon(self):
        self.assertEqual(V.apply(self.base, report(0))['graded_score'], 10)
        self.assertEqual(V.apply(self.base, report(1))['graded_score'], 20)
        self.assertEqual(V.apply(self.base, report(2))['graded_score'], 40)
        self.assertFalse(V.apply(self.base, report(2))['flawless_pass'])

    def test_reference_loss_can_only_lower(self):
        self.assertEqual(V.apply(self.base, report(4, 0))['graded_score'], 10)
        self.assertEqual(V.apply(self.base, report(4, 1))['graded_score'], 25)
        self.assertEqual(V.apply(self.base, report(2, 2))['graded_score'], 40)  # no double punishment

    def test_actual_disputed_examples(self):
        h3 = V.apply(self.base, report(1, 1))
        atlas = V.apply({**self.base, 'graded_score': 85.51}, report(0, 1))
        baff = V.apply({**self.base, 'graded_score': 66.64}, report(1, 1))
        self.assertEqual((h3['graded_score'], atlas['graded_score'], baff['graded_score']), (20.0, 8.55, 13.33))

    def test_uncertain_and_missing_fail_closed(self):
        for r in (None, report(4, uncertain=True)):
            result = V.apply(self.base, r)
            self.assertIsNone(result['graded_score'])
            self.assertIsNone(result['flawless_pass'])
            self.assertEqual(result['fidelity_score'], 100)

    def test_true_richness_still_requires_correctness(self):
        self.assertEqual(V.apply(self.base, report(4))['graded_score'], 100)
        self.assertTrue(V.apply(self.base, report(4))['flawless_pass'])
        self.assertFalse(V.apply({**self.base, 'flawless_pass': False}, report(4))['flawless_pass'])

    def test_idempotent_and_nonmutating(self):
        before = copy.deepcopy(self.base)
        first = V.apply(self.base, report(1))
        self.assertEqual(V.apply(first, report(1))['graded_score'], 20)
        self.assertEqual(self.base, before)

    def test_no_evidence_no_rating(self):
        r = report(0)
        r['visible_evidence'] = []
        with self.assertRaises(ValueError):
            V.apply(self.base, r)

    def test_bad_levels_and_nonfinite_fidelity_rejected(self):
        for value in (True, 5, -1, 1.5, '1'):
            r = report(0)
            r['coverage_level'] = value
            with self.assertRaises(ValueError):
                V.apply(self.base, r)
        for value in (float('nan'), float('inf'), 101, -1):
            with self.assertRaises(ValueError):
                V.apply({**self.base, 'graded_score': value}, report(1))

    def test_refusal_and_format_failure_remain_distinct(self):
        refused = V.apply({'status': 'refused', 'graded_score': None, 'flawless_pass': None}, None)
        failed = V.apply({'status': 'format_failure', 'graded_score': 0, 'flawless_pass': False}, None)
        self.assertIsNone(refused['graded_score'])
        self.assertEqual(failed['graded_score'], 0)
        self.assertFalse(failed['flawless_pass'])

    def test_stale_image_assessments_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            image = root / 'candidate.png'
            reference = root / 'reference.png'
            image.write_bytes(b'candidate fixture')
            reference.write_bytes(b'reference fixture')
            r = report(1)
            r.update(image_sha256=hashlib.sha256(image.read_bytes()).hexdigest(),
                     reference_image='reference.png', reference_image_sha256=hashlib.sha256(reference.read_bytes()).hexdigest())
            V.verify_images(r, image, root)
            image.write_bytes(b'changed')
            with self.assertRaises(ValueError):
                V.verify_images(r, image, root)


if __name__ == '__main__':
    unittest.main()
