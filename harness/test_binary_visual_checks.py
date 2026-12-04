import json
import unittest
from pathlib import Path
import binary_visual_checks as B
import compare_cheap_judges as C


class BinaryVisualChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = json.loads((B.RUN / 'index.json').read_text())['rows']

    def test_plan_is_fourteen_subscription_calls(self):
        plan = list(B.jobs(self.rows))
        self.assertEqual(len(plan), 14)
        self.assertEqual(len({(r['row_id'], v) for r, v in plan}), 14)
        self.assertEqual(sum(v == 'base' for _, v in plan), 10)
        self.assertEqual(sum(v == 'positive' for _, v in plan), 2)

    def test_prompt_is_blind_to_sonnet_and_scores(self):
        text = B.system_prompt() + B.prompt_for(self.rows[0], 'base')
        for banned in ('sonnet', 'haiku', 'coverage', '27.22', 'gpt-6', '100/100', SONNET_LEAK):
            self.assertNotIn(banned, text.lower() if banned == 'sonnet' else text)
        self.assertNotIn('claude', text.lower())

    def test_swap_and_positive_use_existing_images(self):
        row = next(r for r in self.rows if r['row_id'] == B.REVIEWED)
        self.assertEqual(B.images_for(row, 'swap'), list(reversed(B.images_for(row, 'base'))))
        self.assertEqual(B.images_for(row, 'repeat'), B.images_for(row, 'base'))
        for row in self.rows:
            if row['row_id'] in B.POSITIVES:
                images = B.images_for(row, 'positive')
                self.assertEqual(images[0].read_bytes(), images[1].read_bytes())
                self.assertNotEqual(images[0], images[1])

    def test_translation_covers_the_ten_and_rejects_bad_json(self):
        self.assertEqual(set(B.SONNET_TRANSLATION), {r['row_id'] for r in self.rows})
        good = {'version': B.VERSION, 'depiction': False, 'relation': False, 'encoding': True,
                'low_confidence': False, 'evidence': {k: 'seen' for k in B.CHECKS}}
        self.assertEqual(B.validate(good)['encoding'], True)
        with self.assertRaises(ValueError):
            B.validate({**good, 'evidence': {'depiction': 'seen'}})

    def test_translation_is_not_passed_to_the_model(self):
        leaked = B.SONNET_TRANSLATION['pmc-PMC13752573-f1']['why']
        self.assertNotIn(leaked, B.system_prompt())
        self.assertTrue((C.RUN / 'cheap_judge_comparison/claude-sonnet-5-5/pmc-PMC13752573-f1/base/report.json').is_file())


SONNET_LEAK = 'Circle clusters identify ligand forms'


if __name__ == '__main__':
    unittest.main()
