"""Test the replay's verdict offline. None of the libraries is needed."""
import contextlib
import io
import json
import unittest
from pathlib import Path
from unittest import mock

import replay


def published():
    results = {setup: {"versions": {"test": "0"}, "runs": {name: expected for name, (_, expected) in cases.items()}}
               for setup, cases in replay.CASES.items()}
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

    def test_any_changed_or_missing_run(self):
        for setup, cases in replay.CASES.items():
            for name, (_, expected) in cases.items():
                for key in (*expected, None):
                    results = published()
                    if key:
                        results[setup]["runs"][name][key] = "changed"
                    else:
                        del results[setup]["runs"][name]
                    with self.subTest(name=name, key=key):
                        code, output = self.replay(results)
                        self.assertEqual(code, 1, output)
                        self.assertIn(f"NOT REPRODUCED: not the published result for {name}.", output)

    def test_check_flags_exactly_the_runs_without_the_expected_protection(self):
        for cases in replay.CASES.values():
            for name, ((kind, *_), expected) in cases.items():
                protected = expected["deletes"] == 1 if kind == "cap" else expected["asked"]
                self.assertEqual(expected["unmatched"] == [], protected, name)

    def test_could_not_run(self):
        with (mock.patch.object(replay, "observe", side_effect=replay.CannotRun("no network")),
              mock.patch.object(replay.sys, "argv", ["replay.py"]),
              mock.patch.object(replay.sys, "version_info", (3, 13, 0)),
              contextlib.redirect_stderr(io.StringIO()) as output):
            self.assertEqual(replay.main(), 2)
        self.assertIn("Could not run the replay. no network", output.getvalue())


if __name__ == "__main__":
    unittest.main()
