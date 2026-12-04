import re
import unittest
from html.parser import HTMLParser
import pilot_overview as O


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.details = 0
        self.article = None
        self.visible = {}
        self.meters = 0
        self.retired = 0
        self.visible_grade = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'article':
            self.article = attrs['data-id']
            self.visible[self.article] = []
        if tag == 'details':
            if 'open' in attrs:
                raise AssertionError('Historical material must start collapsed')
            self.details += 1
            self.retired += attrs.get('class') == 'retired-ratings'
        self.meters += tag == 'meter'

    def handle_endtag(self, tag):
        if tag == 'details':
            self.details -= 1
        if tag == 'article':
            self.article = None

    def handle_data(self, data):
        if self.article and not self.details:
            self.visible[self.article].append(data)
            if re.search(r'\d+(?:\.\d+)?/(?:100|4)\b', data):
                self.visible_grade.append(data)


class AuditPresentation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        O.main()
        cls.text = (O.RUN / 'overview.html').read_text()
        cls.page = Page()
        cls.page.feed(cls.text)

    def test_unvalidated_numeric_grades_are_not_primary(self):
        self.assertGreaterEqual(len(self.page.visible_grade), 20)
        self.assertEqual(self.page.meters, 0)
        self.assertEqual(self.page.retired, 10)
        self.assertIn('Strict visual-richness scoring is now applied in the scoring code', self.text)
        self.assertIn('Legacy redraw content/flaw result: 100/100', self.text)  # preserved in history

    def test_disputed_drawings_visibly_fail(self):
        for fid in ('pmc-PMC13744791-f3', 'arxiv-2609.03843-f3'):
            visible = ' '.join(self.page.visible[fid])
            self.assertIn('RICHNESS FAIL', visible)
            self.assertNotIn('100/100', visible)
        h3 = ' '.join(self.page.visible['pmc-PMC13744791-f3'])
        self.assertIn('20/100', h3)
        atlas = ' '.join(self.page.visible['arxiv-2609.03843-f3'])
        self.assertIn('8.55/100', atlas)
        wisi = ' '.join(self.page.visible['arxiv-2611.04437-f2'])
        self.assertIn('13.61/100', wisi)

    def test_no_confident_pass_or_note_loss(self):
        for values in self.page.visible.values():
            text = ' '.join(values)
            self.assertNotIn('strict gate met', text)
            self.assertNotIn('Legacy content/flaw check', text)
        self.assertIn('diagram-bench-subscription-10-audit-v1', self.text)
        self.assertIn('These saved drawings used the original v1 prompt', self.text)
        self.assertIn('Sonnet 5.5 is the selected evaluator', self.text)


if __name__ == '__main__':
    unittest.main()
