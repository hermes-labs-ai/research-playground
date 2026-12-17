import unittest
import json
from pathlib import Path
from reconcile import reconcile, load, unique, display


class Workflow(unittest.TestCase):
    def setUp(self):
        self.data = load(Path(__file__).with_name("example.json"))

    def report(self):
        return reconcile(self.data)

    def row(self, n):
        return self.report()["rows"][n - 1]

    def test_run_is_not_destination(self):
        self.assertEqual(self.row(4)["completed"], ["A6"])
        self.assertEqual(self.row(4)["outcome"], "missing")

    def test_retry_with_same_record(self):
        self.assertEqual(self.row(2)["execution"], "multiple")
        self.assertEqual(self.row(2)["outcome"], "one")
        self.assertEqual(self.report()["collapsed"]["records"], 1)

    def test_retry_two_records(self):
        self.assertEqual(self.row(3)["records"], ["R3", "R4"])
        self.assertEqual(self.row(3)["outcome"], "duplicate")

    def test_deadline_inclusive(self):
        self.data["records"][0]["at"] = "2026-12-10T09:05:00Z"
        self.data["coverage"]["records"] = "2026-12-10T09:05:00Z"
        self.assertEqual(self.row(1)["outcome"], "one")

    def test_incomplete_export(self):
        self.data["coverage"]["records"] = None
        self.assertEqual(self.row(1)["outcome"], "unknown")
        self.assertEqual(self.row(3)["outcome"], "duplicate")
        self.assertEqual(self.row(4)["outcome"], "unknown")
        self.assertEqual(self.row(4)["execution"], "one")

    def test_late_not_lost(self):
        self.assertEqual(self.row(6)["outcome"], "missing")
        self.assertEqual(self.row(6)["late_records"], ["R5"])
        self.data["records"].append(dict(id="R7", slot="S6", at="2026-12-10T09:51:00Z"))
        self.assertEqual(self.row(6)["outcome"], "one")
        self.assertTrue(self.row(6)["multiple_records_seen"])

    def test_pending_or_unknown(self):
        self.assertEqual(self.row(7)["outcome"], "unknown")
        self.assertEqual(self.row(8)["outcome"], "pending")
        self.data["coverage"]["records"] = self.data["as_of"]
        self.assertEqual(self.row(7)["outcome"], "missing")
        self.assertEqual(self.row(8)["outcome"], "pending")

    def test_missing_attempt_and_unmapped(self):
        self.assertEqual(self.row(5)["execution"], "missing")
        self.assertEqual(
            self.report()["unmatched"], [dict(slot="X9", attempts=[], records=["R6"])]
        )
        with self.assertRaises(ValueError):
            self.data["records"][-1]["slot"] = "S5"
            self.report()
        self.data["records"][-1]["at"] = "2026-12-10T09:41:00Z"
        self.assertEqual(self.row(5)["outcome"], "one")
        self.assertEqual(self.row(5)["execution"], "missing")

    def test_duplicate_id_conflict(self):
        for k in ("slots", "attempts", "records"):
            with self.subTest(k=k):
                row = dict(self.data[k][0])
                if k != "slots":
                    row["slot"] = "another"
                self.data[k].append(row)
                with self.assertRaises(ValueError):
                    self.report()
                self.data[k].pop()

    def test_bad_coverage_and_future(self):
        for row, key in [
            (self.data["coverage"], "records"),
            (self.data["attempts"][0], "at"),
            (self.data["slots"][0], "due"),
        ]:
            stamp = row[key]
            row[key] = "2026-12-10T10:12:01Z"
            with self.assertRaises(ValueError):
                self.report()
            row[key] = stamp

    def test_undeclared_fields_and_repeated_keys(self):
        self.data["slots"][0]["comment"] = "outside scope"
        with self.assertRaises(ValueError):
            self.report()
        with self.assertRaises(ValueError):
            json.loads('{"id":"a","id":"b"}', object_pairs_hook=unique)

    def test_export_order(self):
        before = self.report()
        for key in ("attempts", "records", "slots"):
            self.data[key].reverse()
        self.assertEqual(before, self.report())

    def test_reader_summary(self):
        output = display(self.report())
        for line in [
            "S4 / A6 / A6 / - / missing / -",
            "S7 / A8 / A8 / - / unknown / -",
            "S6 / A7 / A7 / - / missing / R5",
            "Unmatched slot X9 / attempts - / records R6",
        ]:
            self.assertIn(line, output.splitlines())

    def test_change_coverage_only(self):
        prior = self.report()["rows"]
        self.data["coverage"]["records"] = "2026-12-10T10:05:00Z"
        diff = [r["slot"] for r, s in zip(prior, self.report()["rows"]) if r != s]
        self.assertEqual(diff, ["S7"])

    def test_invalid_date_or_allowance(self):
        self.data["slots"][0]["due"] = "2026-02-30T09:00:00Z"
        with self.assertRaises(ValueError):
            self.report()
        self.setUp()
        self.data["grace_minutes"] = True
        with self.assertRaises(ValueError):
            self.report()

    def test_partial_evidence_while_pending(self):
        self.data["records"] += [
            dict(id=k, slot="S8", at="2026-12-10T10:11:00Z") for k in ("R7", "R8")
        ]
        self.assertEqual(self.row(8)["outcome"], "duplicate")

    def test_old_attempt_export(self):
        self.data["coverage"]["attempts"] = None
        self.assertEqual(self.row(5)["execution"], "unknown")
        self.assertEqual(self.row(5)["outcome"], "missing")
        self.assertEqual(self.row(2)["execution"], "multiple")
