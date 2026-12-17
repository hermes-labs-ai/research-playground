import csv
import tempfile
import unittest
from pathlib import Path

from compare import ROOT, compare, counts, read_export, roster


class PageEvidence(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / 'result.csv'
        self.sites = roster(ROOT / 'sites.txt')
        with (ROOT / 'pages.csv').open(newline='') as stream:
            self.header, *self.rows = csv.reader(stream)

    def check(self):
        with self.path.open('w', newline='') as stream:
            writer = csv.writer(stream)
            writer.writerow(self.header)
            writer.writerows(self.rows)
        return read_export(self.path, self.sites)

    def test_equal_totals_different_rows(self):
        a = read_export(ROOT / 'files.csv', self.sites)
        b = self.check()
        self.assertEqual([k for k, (r, _) in a.items() if r == 'PASS'], ['1', '3'])
        self.assertEqual([k for k, (r, _) in b.items() if r == 'PASS'], ['1', '2'])
        self.assertEqual(b['3'], ('FAIL', 'FAIL'))
        self.assertEqual(b['4'], ('FAIL', 'NOT RUN'))
        report = compare(ROOT / 'sites.txt', ROOT / 'files.csv', self.path)
        self.assertIn('batch passes 2, page verdicts 0, passes with a page pass 0', report)
        self.assertIn('batch passes 2, page verdicts 3, passes with a page pass 2', report)
        self.assertNotIn('https:', report)

    def test_order_and_extra_columns(self):
        self.header.append('first_problem')
        for row in self.rows:
            row.append('detail, with a comma')
        self.rows.reverse()
        self.assertEqual(self.check()['3'], ('FAIL', 'FAIL'))

    def test_pending_page(self):
        self.rows[0][-2:] = ['PASS', 'PENDING']
        self.assertEqual(counts(self.check()), 'batch passes 1, page verdicts 2, passes with a page pass 1')

    def test_incomplete_page(self):
        self.rows[0][-2:] = ['PASS', 'INCOMPLETE']
        self.assertEqual(counts(self.check()), 'batch passes 1, page verdicts 2, passes with a page pass 1')

    def test_missing(self):
        self.rows.pop(1)
        with self.assertRaisesRegex(ValueError, 'missing rows 2'):
            self.check()

    def test_duplicate(self):
        self.rows[2] = self.rows[1]
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            self.check()

    def test_changed_site_or_label(self):
        for column in (1, 2):
            self.rows[1][column], old = 'changed', self.rows[1][column]
            with self.assertRaisesRegex(ValueError, 'changed'):
                self.check()
            self.rows[1][column] = old

    def test_bad_status(self):
        for field, value in [(-1, 'UNKNOWN'), (-2, ''), (-1, 'FAIL')]:
            self.rows[0][-2:] = ['PASS', 'PASS']
            self.rows[0][field] = value
            with self.assertRaises(ValueError):
                self.check()

    def test_malformed_export(self):
        self.rows[0].pop()
        with self.assertRaisesRegex(ValueError, 'fields'):
            self.check()
        self.header[-1] = 'result'
        with self.assertRaisesRegex(ValueError, 'column'):
            self.check()

    def test_invalid_plan(self):
        for content in ('', 'https://a.example/', 'https://a.example/ A\nhttps://a.example/ B'):
            self.path.write_text(content)
            with self.assertRaises(ValueError):
                roster(self.path)


if __name__ == '__main__':
    unittest.main()
