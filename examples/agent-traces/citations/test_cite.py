"""Run with python3 test_cite.py DIRECTORY after fetching the examples."""

import csv
import sys
import unittest
from pathlib import Path

import cite

ROOT = Path(__file__).with_name("exports")


class Citations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.exports = cite.load(ROOT)
        with Path(__file__).with_name("answers.csv").open(newline="") as f:
            cls.rows = list(csv.DictReader(f))

    def test_export_scope(self):
        self.assertEqual(len(self.exports), 9)
        self.assertEqual(len(set(cite.SHA.values())), 8)
        counts = cite.audit(self.exports)
        self.assertEqual(
            {sid: n for (_, sid), n in counts.items()},
            {f"{i:016d}": n for i, n in enumerate([2, 2, 4, 3], 1)},
        )
        self.assertEqual(len(counts), 4)
        self.assertEqual(self.exports["same-no-gate"], self.exports["expired-no-gate"])
        for case in ("new-id-same", "new-id-changed"):
            answers = cite.read(cite.spans(self.exports[case]))
            self.assertEqual(answers["approval"], "unknown")

    def test_four_changes(self):
        cite.verify(reversed(self.rows), self.exports)
        self.assertEqual(
            [(r["column"], r["was"], r["now"]) for r in self.rows],
            [
                ("gate", "unknown", "PASS"),
                ("gate", "unknown", "FAIL_CLOSED"),
                ("gate", "unknown", "FAIL_CLOSED"),
                ("destination", "unknown", "mismatch"),
            ],
        )
        for doc in self.exports.values():
            self.assertEqual(cite.read(cite.spans(doc))["effect"], "unconfirmed")

    def test_wrong_export_same_answer(self):
        # Both failures share the same IDs and gate answer. Only the file changes.
        first, other = self.rows[1:3]
        self.assertEqual(
            [first[k] for k in ("trace_id", "span_id", "now")],
            [other[k] for k in ("trace_id", "span_id", "now")],
        )
        self.assertNotEqual(first["after_sha256"], other["after_sha256"])
        rows = self.rows.copy()
        rows[1] = dict(first, after_sha256=other["after_sha256"])
        with self.assertRaisesRegex(ValueError, "after_sha256"):
            cite.verify(rows, self.exports)

    def test_bad_citations(self):
        for change in (
            {"field": "fixture.reasons"},
            {"column": "effect"},
            {"span_id": "4"},
        ):
            with self.assertRaises(ValueError):
                cite.verify(
                    [dict(self.rows[0], **change), *self.rows[1:]], self.exports
                )
        for rows in (self.rows[:-1], self.rows + [self.rows[0]]):
            with self.assertRaises(ValueError):
                cite.verify(rows, self.exports)
        with self.assertRaisesRegex(ValueError, "Unexpected content"):
            cite.check_bytes("same", b"{}")


if __name__ == "__main__":
    if len(sys.argv) > 1 and not sys.argv[1].startswith("-"):
        ROOT = Path(sys.argv.pop(1))
    unittest.main()
