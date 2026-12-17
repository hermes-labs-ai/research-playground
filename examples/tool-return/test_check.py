import json
from pathlib import Path
import unittest

from check import check


class TestTicket(unittest.TestCase):
    def setUp(self):
        self.report = json.loads(Path(__file__).with_name("recorded.json").read_text())

    def test_order_does_not_matter(self):
        self.report["cases"].reverse()
        check(self.report)

    def test_both_controls_required(self):
        self.report["cases"].pop()
        with self.assertRaisesRegex(ValueError, "Missing"):
            check(self.report)

    def test_duplicates_cannot_replace_missing_control(self):
        rows = self.report["cases"]
        rows[-1] = rows[3]
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            check(self.report)

    def test_misleading_notice_or_counts(self):
        row = self.report["cases"][2]
        original = dict(row)
        for field, value in (
            ("ticket_marker", True),
            ("tool_runs", 0),
            ("tool_runs", True),
            ("requests", 1),
            ("output_chars", 20001),
            ("next_request", "original text"),
        ):
            with self.subTest(field=field), self.assertRaises(ValueError):
                row.update(original)
                row[field] = value
                check(self.report)
