"""Test the replay's verdict offline. The three libraries are not needed."""
import contextlib
import csv
import io
import json
import unittest
from pathlib import Path
from unittest import mock

import replay


def published():
    results = {setup: {"versions": {"test": "0"}, "rows": rows} for setup, rows in replay.EXPECTED.items()}
    results["datasets"]["codes"] = replay.CODES
    return json.loads(json.dumps(results))  # a copy, in the form the probes send it


class Verdict(unittest.TestCase):
    def replay(self, results):
        output = io.StringIO()
        with (mock.patch.object(replay, "observe", side_effect=lambda setup, _: results[setup]),
              contextlib.redirect_stdout(output)):
            return replay.replay(Path("unused")), output.getvalue()

    def test_published_result(self):
        code, output = self.replay(published())
        self.assertEqual(code, 0, output)
        self.assertIn("\nREPRODUCED", output)

    def test_any_changed_or_missing_row(self):
        for setup, rows in replay.EXPECTED.items():
            for name in rows:
                for change in (lambda rows, name=name: rows[name].pop(), lambda rows, name=name: rows.pop(name)):
                    results = published()
                    change(results[setup]["rows"])
                    with self.subTest(setup=setup, name=name):
                        code, output = self.replay(results)
                        self.assertEqual(code, 1, output)
                        self.assertIn(f"NOT REPRODUCED: not the published result for {setup}: {name}.", output)

    def test_any_changed_exit_code(self):
        for tool, codes in replay.CODES.items():
            for name in codes:
                results = published()
                results["datasets"]["codes"][tool][name] += 1
                with self.subTest(tool=tool, name=name):
                    self.assertEqual(self.replay(results)[0], 1)

    def test_could_not_run(self):
        with (mock.patch.object(replay, "observe", side_effect=replay.CannotRun("no network")),
              mock.patch.object(replay.sys, "argv", ["replay.py"]),
              mock.patch.object(replay.sys, "version_info", (3, 13, 0)),
              contextlib.redirect_stderr(io.StringIO()) as output):
            self.assertEqual(replay.main(), 2)
        self.assertIn("Could not run the replay. no network", output.getvalue())

    def test_clean_sample_holds_the_expected_rows(self):
        with open(replay.sample(replay.CLEAN), encoding="utf-8", newline="") as f:
            self.assertEqual(list(csv.DictReader(f)), replay.RIGHT)


if __name__ == "__main__":
    unittest.main()
