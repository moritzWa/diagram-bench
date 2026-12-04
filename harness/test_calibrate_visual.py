import copy
import unittest
import calibrate_visual as V
import calibrate_visual_v2 as V2


def valid():
    profile = {axis: {'score': 3, 'evidence': 'Upper pathway depicts a directed feedback loop.',
                      'gap': 'One intermediate boundary remains implicit.', 'scope_ids': ['N1'], 'uncertain': False}
               for axis in V.AXES}
    return {'version': V.VERSION, 'images': {'A': copy.deepcopy(profile), 'B': copy.deepcopy(profile)}}


class VisualCalibration(unittest.TestCase):
    def test_valid_report(self):
        report = valid()
        self.assertIs(V.validate(report, {'N1'}), report)

    def test_noncompensatory_gate(self):
        profile = valid()['images']['A']
        self.assertTrue(V.visual_pass(profile))
        profile['representation']['score'] = 1
        for axis in V.AXES[1:]:
            profile[axis]['score'] = 4
        self.assertFalse(V.visual_pass(profile))

    def test_uncertainty_prevents_pass(self):
        profile = valid()['images']['A']
        profile['representation']['uncertain'] = True
        self.assertFalse(V.visual_pass(profile))

    def test_no_boolean_or_out_of_range_scores(self):
        for score in [True, -1, 5, 2.5, '3']:
            report = valid()
            report['images']['A']['representation']['score'] = score
            with self.assertRaises(ValueError):
                V.validate(report, {'N1'})

    def test_reject_missing_gap_or_fake_scope(self):
        for field, value in [('gap', ''), ('scope_ids', ['fake']), ('evidence', 'bland')]:
            report = valid()
            report['images']['B']['semantic_encoding'][field] = value
            with self.assertRaises(ValueError):
                V.validate(report, {'N1'})

    def test_extra_overall_score_rejected(self):
        report = valid()
        report['overall_score'] = 99
        with self.assertRaises(ValueError):
            V.validate(report, {'N1'})

    def test_central_gap_cannot_receive_strong_score(self):
        report = valid()
        report['version'] = V2.VERSION
        for profile in report['images'].values():
            for entry in profile.values():
                entry['central_gap'] = False
        V2.validate(report, {'N1'})
        report['images']['A']['representation']['central_gap'] = True
        with self.assertRaisesRegex(ValueError, 'central explanatory gap'):
            V2.validate(report, {'N1'})
        report['images']['A']['representation']['score'] = 2
        V2.validate(report, {'N1'})


if __name__ == '__main__':
    unittest.main()
