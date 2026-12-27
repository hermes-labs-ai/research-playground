"""Offline tests of the verdict. DSPy is not needed."""

import unittest

from replay import judge

DIVISION = {
    "control_score": 100.0, "control_calls": 1, "empty_calls": 0, "score": None,
    "error": "ZeroDivisionError", "message": "division by zero",
    "file": "evaluate.py", "raised_file": "evaluate.py",
}
NAMED = {**DIVISION, "error": "ValueError", "message": "the devset has no examples"}


class VerdictTest(unittest.TestCase):
    def assert_fails_on_either_side(self, **change):
        self.assertEqual(judge({**DIVISION, **change}, NAMED), 1)
        self.assertEqual(judge(DIVISION, {**NAMED, **change}), 1)

    def test_division_error_then_named_devset_passes(self):
        self.assertEqual(judge(DIVISION, NAMED), 0)

    def test_same_outcome_on_both_sides_fails(self):
        self.assertEqual(judge(DIVISION, DIVISION), 1)
        self.assertEqual(judge(NAMED, NAMED), 1)

    def test_swapped_releases_fail(self):
        self.assertEqual(judge(NAMED, DIVISION), 1)

    def test_returned_score_fails(self):
        self.assert_fails_on_either_side(score=0.0, error=None, message=None, raised_file=None)

    def test_failed_control_fails(self):
        self.assert_fails_on_either_side(control_score=0.0)
        self.assert_fails_on_either_side(control_calls=0)

    def test_program_call_on_the_empty_set_fails(self):
        self.assert_fails_on_either_side(empty_calls=1)

    def test_error_from_another_file_fails(self):
        self.assert_fails_on_either_side(raised_file="replay.py")

    def test_value_error_that_does_not_mention_the_devset_fails(self):
        self.assertEqual(judge(DIVISION, {**NAMED, "message": "invalid input"}), 1)


if __name__ == "__main__":
    unittest.main()
