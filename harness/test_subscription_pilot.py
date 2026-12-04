import json
import copy
import tempfile
from types import SimpleNamespace
import unittest
from pathlib import Path
from unittest.mock import patch

import pilot_sources as P
import subscription_pilot as H


class Sources(unittest.TestCase):
    def setUp(self):
        self.paper = {'abstract': 'A' * 100, 'caption': 'The target caption.', 'sections': [
            {'section': 'S1: Methods', 'title': 'Methods', 'parents': [],
             'paragraphs': ['Figure 2 shows a loop.', 'A second method.']},
            {'section': 'S2: Test', 'title': 'Test', 'parents': ['Introduction'],
             'paragraphs': ['Background.', 'Figs. 1–3 show the context.']}]}

    def test_cites_and_dropped_ancestry(self):
        selected = P.cited_sections(self.paper, 2)
        self.assertEqual(selected, {'S1: Methods': None, 'S2: Test': [2]})
        brief = P.build(self.paper, selected, [])
        self.assertIn('A second method.', brief)
        self.assertNotIn('Background.', brief)

    def test_needed_quote_in_selected_paragraphs(self):
        entry = {'section': 'S1: Methods', 'paragraphs': [2], 'quote': 'Figure 2 shows a loop.'}
        with self.assertRaisesRegex(ValueError, 'selected paragraphs'):
            P.build(self.paper, {}, [entry])

    def test_needed_missing_quote_or_section_rejected(self):
        for sec, quote in [('S1: Methods', 'invented'), ('S404', 'Figure 2')]:
            with self.assertRaises(ValueError):
                P.build(self.paper, {}, [{'section': sec, 'paragraphs': None, 'quote': quote}])

    def test_html_nested_figure_label_math_and_ownership(self):
        html = '''<article><div class="ltx_abstract">''' + 'abstract ' * 20 + '''</div>
        <section><h2>Methods</h2><p>Figure 3 shows <math alttext="x+y">junk</math>.</p>
        <figure class="ltx_figure"><figcaption><span class="ltx_tag_figure"><span>Figure 3</span>: </span>Caption</figcaption></figure>
        <section><h3>Details</h3><p>Nested content</p></section></section></article>'''
        result = P.article(html, 'arxiv', 3)
        self.assertEqual(result['sections'][0]['paragraphs'], ['Figure 3 shows x+y .'])
        self.assertEqual(result['sections'][1]['paragraphs'], ['Nested content'])
        self.assertNotIn('Caption', result['sections'][0]['paragraphs'][0])

    def test_fixed_ten_match_frozen(self):
        frozen = json.loads((H.ROOT / 'browser/frozen_selection.json').read_text())
        self.assertEqual(len(set(H.IDS)), 10)
        self.assertTrue(set(H.IDS) <= set(frozen['accepted_ids']))

    def test_rubric_rejects_nonliteral_quotes_without_mutation(self):
        folder = H.OUT / 'rows' / H.IDS[0]
        rub = json.loads((folder / 'rubric.json').read_text())
        original = copy.deepcopy(rub)
        brief = (folder / 'brief.md').read_text()
        md = (H.ROOT / 'prompts/rubric_writer.md').read_text().split('## Pass 2: rubric pass', 1)[1]
        schema = json.loads(H.J.md_block(md.replace('### Output JSON Schema', '## Output JSON Schema'), 'Output JSON Schema', 'json'))
        self.assertEqual(H.rubric_errors(rub, schema, H.IDS[0], rub['needed_sections'], brief), [])
        rub['content_items'][0]['brief_quote'] = 'An invented quote that the brief never states.'
        self.assertTrue(any('quote not in brief' in e for e in H.rubric_errors(rub, schema, H.IDS[0], rub['needed_sections'], brief)))
        self.assertEqual(rub['content_items'][1:], original['content_items'][1:])


class Resume(unittest.TestCase):
    def test_exact_input_reuse_and_corruption_guard(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            def respond(command, **kwargs):
                reply = Path(command[command.index('--out') + 1])
                reply.write_text('saved response')
                H.save(reply.with_suffix('.usage.json'), {'assistant_models': ['openai/' + H.MODEL]})
                return SimpleNamespace(returncode=0, stderr='')
            with patch.object(H, 'quota'), patch.object(H.subprocess, 'run', side_effect=respond) as run:
                self.assertEqual(H.call(folder, 'test', 'prompt'), 'saved response')
                self.assertEqual(H.call(folder, 'test', 'prompt'), 'saved response')
                self.assertEqual(run.call_count, 1)
                with self.assertRaisesRegex(RuntimeError, 'Inputs changed'):
                    H.call(folder, 'test', 'changed prompt')
                (folder / 'test.reply.txt').write_text('corrupt')
                with self.assertRaisesRegex(RuntimeError, 'failed/interrupted'):
                    H.call(folder, 'test', 'prompt')
                self.assertEqual(run.call_count, 1)

    def test_quota_stop_at_85_percent(self):
        data = {'rate_limit': {'allowed': True, 'primary_window': {'used_percent': 85}}}
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(H, 'OUT', Path(directory)), patch.object(H.subprocess, 'run',
                    return_value=SimpleNamespace(returncode=0, stdout=json.dumps(data))):
                with self.assertRaisesRegex(RuntimeError, '85%'):
                    H.quota()

    def test_error_receipt_never_retries(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            H.save(folder / 'test.receipt.json', {'input_sha256': 'wrong', 'status': 'error'})
            with patch.object(H, 'quota', side_effect=AssertionError('must not call')):
                with self.assertRaisesRegex(RuntimeError, 'Inputs changed'):
                    H.call(folder, 'test', 'prompt')


if __name__ == '__main__':
    unittest.main()
