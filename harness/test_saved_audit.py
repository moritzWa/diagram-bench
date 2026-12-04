import json
import unittest
from pathlib import Path
import audit_saved_comparisons as A


class SavedAudit(unittest.TestCase):
    def test_groups_and_counts(self):
        self.assertEqual(len(A.FINDINGS), 10)
        tests = [r for r in A.FINDINGS if r['group'] == 'held_out']
        self.assertEqual(len(tests), 8)
        self.assertEqual({s: sum(r['redraw_verdict'] == s for r in tests) for s in ('pass', 'fail', 'uncertain')},
                         {'pass': 3, 'fail': 4, 'uncertain': 1})
        self.assertEqual({r['row_id'] for r in A.FINDINGS if r['group'] == 'human_anchor'}, A.ANCHORS)

    def test_generation_and_raw_scientific_artifacts_unchanged(self):
        saved = json.loads((A.OUT / 'preserved_inputs_sha256.json').read_text())
        self.assertEqual(A.hash_inputs(), saved)

    def test_all_source_citations_resolve(self):
        for record in A.FINDINGS:
            self.assertTrue(A.source_evidence(record['row_id']))

    def test_wheat_claim_exists_in_paper_but_not_brief(self):
        entries = A.source_evidence('pmc-PMC13690664-f7')
        affected = [e for e in entries if e['query'] == '0.457']
        self.assertTrue(affected)
        self.assertTrue(all(not e['whole_paragraph_in_original_brief'] for e in affected))

    def test_order_identity_and_verdict_vs_axis_change(self):
        controls = A.controls_audit()
        self.assertEqual(len(controls), 5)
        er = next(c for c in controls if c['version'] == 'visual_calibration_v2' and c['row_id'] == 'pmc-PMC13752564-f3')
        self.assertEqual(er['verdict_flips'], [])
        encoding = next(c for c in er['changes'] if c['role'] == 'candidate' and c['axis'] == 'semantic_encoding')
        self.assertEqual((encoding['score_before'], encoding['score_after']), (3, 2))

    def test_raw_equation_conflict_preserved(self):
        text = (A.OUT / 'toxicokinetics_eq4.xml').read_text()
        self.assertIn('max', text)
        entries = A.source_evidence('pmc-PMC13752131-f1')
        self.assertTrue(any('cannot exceed the value of 1' in e['quote'] for e in entries))


if __name__ == '__main__':
    unittest.main()
