import contextlib
import io
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import check


class TestReplay(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.root = root / "replay"
        self.books = root / "notebooks"
        shutil.copytree(check.HERE.parent / "notebooks", self.books)
        shutil.copytree(check.HERE / "expected", self.root / "expected")
        shutil.copyfile(check.HERE / "code-sha256.json", self.root / "code-sha256.json")

    def test_six_fresh_programs_and_both_controls(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            check.check(self.root)
        self.assertEqual(output.getvalue().count("printed output matches"), 6)
        self.assertIn("+1 second: same", output.getvalue())
        self.assertIn("+1 hour: only", output.getvalue())

    def test_changed_code_stops_before_execution(self):
        path = self.books / "telemetry.ipynb"
        book = json.loads(path.read_text(encoding="utf-8"))
        cell = next(c for c in book["cells"] if c["cell_type"] == "code")
        cell["source"] = "".join(cell["source"]) + "\n# edited"
        path.write_text(json.dumps(book), encoding="utf-8")
        with patch.object(check, "run") as execute, self.assertRaisesRegex(ValueError, "code changed"):
            check.check(self.root)
        execute.assert_not_called()

    def test_roster_change(self):
        (self.books / "asymmetric.ipynb").rename(self.books / "other.ipynb")
        with self.assertRaisesRegex(ValueError, "roster"):
            check.check(self.root)

    def test_wrong_transcript(self):
        (self.root / "expected" / "asymmetric.txt").write_text("wrong\n", encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(ValueError, "-wrong"):
            check.check(self.root)

    def test_exceptions_do_not_pass(self):
        with self.assertRaisesRegex(ValueError, "AssertionError"):
            check.run(["assert False"])

    def test_control_perturbs_raw_sum_only(self):
        original = check.sources(self.books / "telemetry.ipynb")
        self.assertEqual(check.change(original, 1)[0],
                         original[0].replace("177_132_307_861_000", "177_132_308_861_000"))
        self.assertEqual(check.change(original, 3600)[1:], original[1:])
        self.assertNotEqual(check.digest(check.change(original, 1)), check.digest(original))
        self.assertNotEqual(check.digest(["a", "b"]), check.digest(["ab"]))
