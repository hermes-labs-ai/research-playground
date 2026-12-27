"""Offline tests of the verdict. Ragas is not needed."""

import copy
import unittest

from replay import DEFAULT_JUDGE, NAMED_JUDGE, differences


def seen(scores=None, message=None, model=DEFAULT_JUDGE, error_logs=None, warnings_printed=0):
    return {"scores": scores, "error": "InstructorRetryException" if message else None, "message": message,
            "models": [model], "error_logs": error_logs or {}, "warnings_printed": warnings_printed}


NAN = float("nan")
NOT_FOUND = "Error code: 404 - model not found"
EXPECTED = {
    "served": {"evaluate": seen([1.0, 1.0]), "direct": seen([1.0]), "experiment": seen([1.0, 1.0])},
    "retired": {
        "evaluate": seen([NAN, NAN], error_logs={"ragas": 2, "instructor": 4}),
        "evaluate_raise": seen(message=NOT_FOUND),
        "direct": seen(message=NOT_FOUND),
        "experiment": seen([], warnings_printed=2),
    },
    "named": seen([1.0, 1.0], model=NAMED_JUDGE),
    "needs_judge": True,
    "outside": [],
}


class VerdictTest(unittest.TestCase):
    def assert_differs(self, part, call, value, problem):
        result = copy.deepcopy(EXPECTED)
        result[part][call] = value
        found = differences(result)
        self.assertEqual(len(found), 1, found)
        self.assertIn(problem, found[0])

    def test_expected_result_passes(self):
        self.assertEqual(differences(EXPECTED), [])

    def test_failed_control_fails(self):
        for call, scores in (("evaluate", [1.0, NAN]), ("direct", [0.0]), ("experiment", [1.0])):
            self.assert_differs("served", call, seen(scores), "control")

    def test_other_default_judge_fails(self):
        self.assert_differs("served", "evaluate", seen([1.0, 1.0], model="another-model"), "control")

    def test_evaluate_that_raises_fails(self):
        self.assert_differs("retired", "evaluate", seen(message=NOT_FOUND), "evaluate() did not return nan")

    def test_evaluate_with_a_real_score_fails(self):
        for scores in ([1.0, 1.0], [NAN, 1.0], [0.0, 0.0], []):
            self.assert_differs("retired", "evaluate", seen(scores, error_logs={"ragas": 2}), "evaluate() did not return nan")

    def test_evaluate_without_error_logs_fails(self):
        for logs in ({}, {"instructor": 4}, {"ragas": 1}):
            self.assert_differs("retired", "evaluate", seen([NAN, NAN], error_logs=logs),
                                "evaluate() did not return nan")

    def test_raise_exceptions_that_returns_fails(self):
        self.assert_differs("retired", "evaluate_raise", seen([NAN, NAN]), "raise_exceptions=True")

    def test_error_other_than_the_404_fails(self):
        for call in ("evaluate_raise", "direct"):
            self.assert_differs("retired", call, seen(message="Connection error."), "did not raise the 404")

    def test_experiment_that_keeps_or_raises_fails(self):
        for value in (seen([NAN, NAN]), seen(message=NOT_FOUND), seen([])):
            self.assert_differs("retired", "experiment", value, "@experiment")

    def test_named_judge_must_be_the_one_asked(self):
        result = {**EXPECTED, "named": seen([1.0, 1.0])}
        self.assertEqual(len(differences(result)), 1)

    def test_optional_judge_or_outside_connection_fails(self):
        self.assertEqual(len(differences({**EXPECTED, "needs_judge": False})), 1)
        self.assertEqual(len(differences({**EXPECTED, "outside": ["192.0.2.1"]})), 1)


if __name__ == "__main__":
    unittest.main()
