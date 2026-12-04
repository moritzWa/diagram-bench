import json
import tempfile
import unittest
from pathlib import Path
import generate as G
import rescore_richness as R
import visual_richness as V


class PromptVersions(unittest.TestCase):
    def test_v2_adds_exactly_one_generic_sentence(self):
        v1 = G.load_task_template('v1')
        v2 = G.load_task_template('v2')
        sentence = ('Create a visually explanatory scientific diagram, using graphics to communicate '
                    'the mechanisms and relationships rather than primarily summarizing them in text boxes.')
        self.assertEqual(v2.replace('\n\n' + sentence, '', 1), v1)
        self.assertEqual(v2.count(sentence), 1)
        self.assertEqual(G.load_task_template(), v1)  # historical callers stay pinned

    def test_refuse_mixed_existing_generations(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            p = root / 'row/model/s1.json'
            p.parent.mkdir(parents=True)
            p.write_text('{}')  # historical outputs predate version metadata
            with self.assertRaisesRegex(ValueError, 'fresh --root'):
                G.ensure_prompt_protocol(root, 'v2', G.load_task_template('v2'))
            G.ensure_prompt_protocol(root, 'v1', G.load_task_template('v1'))

    def test_protocol_is_stable_and_dry_checks_do_not_write(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            G.ensure_prompt_protocol(root, 'v2', 'template')
            self.assertFalse((root / 'generation_protocol.json').exists())
            G.ensure_prompt_protocol(root, 'v2', 'template', write=True)
            with self.assertRaises(ValueError):
                G.ensure_prompt_protocol(root, 'v2', 'changed')
            gen = root / 'row/model/s1.json'
            gen.parent.mkdir(parents=True)
            gen.write_text('{"prompt_version":"v1"}')
            with self.assertRaises(ValueError):
                G.ensure_prompt_protocol(root, 'v2', 'template')

    def test_wisi_scene_gets_token_credit_not_automatic_pass(self):
        coverage, retention, _, evidence, gaps, _ = R.ASSESSMENTS['arxiv-2611.04437-f2']
        self.assertEqual((coverage, retention), (1, 1))
        score = V.apply({'graded_score': 68.04, 'flawless_pass': False}, {
            'version': V.VERSION, 'coverage_level': coverage, 'reference_retention_level': retention,
            'visible_evidence': evidence, 'missing_visual_explanation': gaps, 'uncertain': False})
        self.assertEqual(score['graded_score'], 13.61)


if __name__ == '__main__':
    unittest.main()
