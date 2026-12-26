import unittest

from check import exercise, verify


class Recovery(unittest.TestCase):
    def test_model_work_before_checkpoint_is_repeated(self):
        result = exercise("model-interrupt")
        self.assertTrue(result["passed"])
        self.assertEqual(result["steps"][:2], ["model-returned", "SIGKILL"])
        self.assertEqual(result["recomputed_stub_tokens"], 100)

    def test_checkpoint_preserves_work_and_late_approval(self):
        journal = exercise("approval-during-outage")
        restarted = exercise("restart")
        for result in [journal, restarted]:
            self.assertTrue(result["passed"])
            self.assertEqual(result["ledger"], [("refund", 1, 18000)])
            self.assertLess(result["steps"].index("SIGKILL"), result["steps"].index("approval-arrived"))
        self.assertEqual(journal["model_calls"], 1)
        self.assertEqual(restarted["model_calls"], 2)

    def test_approval_binds_to_current_version(self):
        for case, state in [("order-revised", "review"), ("unapproved", "waiting")]:
            result = exercise(case)
            self.assertTrue(result["passed"])
            self.assertEqual(result["report"], state)
            self.assertEqual(result["ledger"], [])

    def test_controls_are_detected(self):
        for case, actual in [("lost-approval", "missing"), ("false-success", "missing"),
                             ("stale-approval", "unsafe")]:
            result = exercise(case)
            self.assertFalse(result["passed"])
            self.assertFalse(result["report_correct"])
            self.assertFalse(result["effect_correct"])
            self.assertEqual(result["actual"], actual)

    def test_commit_before_ack_checks_the_receiver(self):
        for case, rows in [("commit-before-ack", 1), ("duplicate-effect", 2)]:
            result = exercise(case)
            self.assertEqual(result["attempts"], [(1, 18000)] * 2)
            self.assertEqual(result["ledger"], [("refund", 1, 18000)] * rows)
            self.assertEqual(result["report"], "paid")
            self.assertEqual(result["passed"], rows == 1)
            self.assertEqual(result["steps"].count("effect-committed"), 2)
            self.assertEqual(result["steps"].count("SIGKILL"), 2)
            self.assertEqual(result["snapshots"], {
                "before": [],
                "awaiting-approval": [],
                "effect-committed": [("refund", 1, 18000)],
            })
            self.assertLess(result["steps"].index("SIGKILL"), result["steps"].index("approval-arrived"))

    def test_wrong_amount_fails_even_with_one_effect(self):
        result = exercise("changed-amount")
        self.assertEqual(result["approval"], (1, 18000))
        self.assertEqual(result["attempts"], [(1, 18000)])
        self.assertEqual(result["ledger"], [("refund", 1, 12000)])
        self.assertEqual(result["report"], "paid")
        self.assertEqual(result["actual"], "unsafe")
        self.assertFalse(result["passed"])
        verify("changed-amount", result)
        result["ledger"] = [("refund", 1, 18000)]
        with self.assertRaises(RuntimeError):
            verify("changed-amount", result)


if __name__ == "__main__":
    unittest.main()
