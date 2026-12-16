"""Check the worked example and every combination available in the lab."""
import itertools
import json
from pathlib import Path
import unittest

from receipt import TARGET, app, read_export


class ReceiptTests(unittest.TestCase):
    def test_lesson_exports(self):
        for team in ("blue", "gold"):
            path = Path(__file__).parent / team / "trace.json"
            for row in json.loads(path.read_text(encoding="utf-8")):
                self.assertEqual({key: row[key] for key in TARGET}, TARGET)
        for gate, source, request, answers in [
            (False, "No record", "P4", ("Unknown", "Unknown")),
            (True, "No record", "P4", ("Yes", "Unknown")),
            (True, "Queue service", "P3", ("Yes", "Unknown")),
            (True, "Queue service", "P4", ("Yes", "Yes")),
            (False, "Queue service", "P4", ("Unknown", "Yes")),
        ]:
            self.assertEqual(read_export(gate, source, request, "T17", "A")[:2], answers)

    def test_all_settings(self):
        settings = itertools.product(
            (False, True), ("No record", "Agent", "Queue service"),
            ("P3", "P4"), ("T17", "T18"), ("A", "B")
        )
        for visible, *fields in settings:
            with self.subTest(visible=visible, fields=fields):
                passed, moved, why = read_export(visible, *fields)
                self.assertEqual(passed, "Yes" if visible else "Unknown")
                match = fields == ["Queue service", "P4", "T17", "A"]
                self.assertEqual(moved, "Yes" if match else "Unknown")
                self.assertTrue(why)

    def test_initial_view(self):
        _, scope = app.run()
        self.assertEqual(
            [scope[k].value for k in ("gate", "source", "request", "ticket", "queue")],
            [True, "Queue service", "P3", "T17", "A"],
        )
