"""Offline tests of the verdict and the probe's environment. Inspect AI is not needed."""

import unittest

from replay import judge, probe_environment


def result(*scores):
    """Build one release's result from its six scores, in table order."""
    pairs = (("1234567", "1234599"), ("100001", "100002"), ("20261227", "20261231"),
             ("42", "43"), ("1234567", "1234567"), ("1234.567", "1234.599"))
    return {"rows": [
        {"target": target, "answer": answer, "score": score, "accuracy": 1.0 if score == "C" else 0.0}
        for (target, answer), score in zip(pairs, scores)
    ]}


OLD = result("C", "C", "C", "I", "C", "C")
NEW = result("I", "I", "I", "I", "C", "C")


class VerdictTest(unittest.TestCase):
    def test_expected_pair_passes(self):
        self.assertEqual(judge(OLD, NEW), 0)

    def test_same_behavior_on_both_sides_fails(self):
        self.assertEqual(judge(OLD, OLD), 1)
        self.assertEqual(judge(NEW, NEW), 1)

    def test_swapped_releases_fail(self):
        self.assertEqual(judge(NEW, OLD), 1)

    def test_failed_wrong_answer_control_fails(self):
        self.assertEqual(judge(result("C", "C", "C", "C", "C", "C"), NEW), 1)
        self.assertEqual(judge(OLD, result("I", "I", "I", "C", "C", "C")), 1)

    def test_failed_exact_match_control_fails(self):
        self.assertEqual(judge(result("C", "C", "C", "I", "I", "C"), NEW), 1)
        self.assertEqual(judge(OLD, result("I", "I", "I", "I", "I", "C")), 1)

    def test_one_near_miss_still_correct_fails(self):
        self.assertEqual(judge(OLD, result("I", "C", "I", "I", "C", "C")), 1)

    def test_changed_decimal_row_fails(self):
        self.assertEqual(judge(OLD, result("I", "I", "I", "I", "C", "I")), 1)

    def test_missing_row_fails(self):
        self.assertEqual(judge({"rows": OLD["rows"][:-1]}, NEW), 1)
        self.assertEqual(judge(OLD, {"rows": NEW["rows"][:-1]}), 1)

    def test_accuracy_that_disagrees_with_the_score_fails(self):
        rows = [{**NEW["rows"][0], "accuracy": 1.0}, *NEW["rows"][1:]]
        self.assertEqual(judge(OLD, {"rows": rows}), 1)


class EnvironmentTest(unittest.TestCase):
    def test_keys_and_settings_that_redirect_or_trace_are_removed(self):
        reader = {"OPENAI_API_KEY": "x", "INSPECT_LOG_DIR": "x", "inspect_eval_model": "x",
                  "OTEL_EXPORTER_OTLP_ENDPOINT": "x", "LANGSMITH_TRACING": "x", "https_proxy": "x",
                  "HOME": "/reader", "PATH": "/bin"}
        self.assertEqual(probe_environment(reader, "/run"),
                         {"PATH": "/bin", "HOME": "/run", "USERPROFILE": "/run"})


if __name__ == "__main__":
    unittest.main()
