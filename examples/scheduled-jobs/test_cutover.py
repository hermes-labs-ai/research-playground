import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from cutover import check
from reconcile import load

HERE = Path(__file__).resolve().parent


class Cutover(unittest.TestCase):
    def setUp(self):
        self.plan = load(HERE / "cutover.json")

    def test_matching_totals_hide_gap_and_overlap(self):
        report = check(self.plan)
        self.assertEqual(report["expected"], report["assignments"])
        self.assertEqual(report["exceptions"], 2)
        self.assertEqual(
            [
                (r["expected"], r["old"], r["new"], r["status"])
                for r in report["rows"]
                if r["status"] != "covered"
            ],
            [("S4", ["A4"], ["B1"], "overlap"), ("S5", [], [], "gap")],
        )

    def test_order_and_ids_are_local(self):
        before = check(self.plan)
        for key in ("expected", "old", "new"):
            self.plan[key].reverse()
        self.assertEqual(check(self.plan), before)
        self.plan["new"][0]["slot"] = "A1"
        self.assertEqual(check(self.plan)["exceptions"], 2)

    def test_extra_time_and_two_distinct_assignments_on_one_scheduler(self):
        self.plan["old"].append(dict(slot="A5", due=self.plan["old"][0]["due"]))
        self.plan["new"][0]["due"] = "2026-12-10T09:40:01Z"
        rows = check(self.plan)["rows"]
        self.assertEqual(rows[0]["status"], "overlap")
        self.assertEqual(rows[0]["old"], ["A1", "A5"])
        self.assertEqual(rows[4]["status"], "gap")
        self.assertEqual(rows[5]["status"], "extra")
        self.assertIsNone(rows[5]["expected"])

    def test_empty_sides(self):
        self.plan["new"] = []
        self.plan["old"] = self.plan["expected"]
        self.assertEqual(check(self.plan)["exceptions"], 0)
        self.plan["old"] = []
        self.assertEqual(check(self.plan)["exceptions"], 8)

    def test_incomplete_or_ambiguous_input(self):
        for changes in (
            dict(expected=[]),
            dict(new=None),
            dict(old=self.plan["old"] * 2),
            dict(expected=self.plan["expected"] + self.plan["old"]),
            dict(old=[dict(slot="A1", due="2026-12-10T09:00:00")]),
            dict(old=[dict(slot="A1", due="2026-02-30T09:00:00Z")]),
            dict(new=[dict(slot="B1")]),
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                check({**self.plan, **changes})

    def test_cli_and_single_time_correction(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "plan.json"

            def run(*args):
                return subprocess.run(
                    [sys.executable, HERE / "cutover.py", *args],
                    cwd=work,
                    text=True,
                    capture_output=True,
                    timeout=10,
                )

            broken = run()
            self.assertEqual(broken.returncode, 1)
            self.assertIn("S4 / A4 / B1 / overlap", broken.stdout)
            self.plan["new"][0]["due"] = self.plan["expected"][4]["due"]
            path.write_text(json.dumps(self.plan), encoding="utf8")
            fixed = run("--json", path)
            self.assertEqual(fixed.returncode, 0)
            self.assertEqual(json.loads(fixed.stdout)["exceptions"], 0)
            self.assertEqual(load(path), self.plan)
            path.write_text('{"old":[],"old":[]}', encoding="utf8")
            invalid = run(path)
            self.assertEqual(invalid.returncode, 2)
            self.assertIn("Repeated JSON field", invalid.stderr)
            self.assertEqual(invalid.stdout, "")
