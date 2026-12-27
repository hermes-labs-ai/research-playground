"""Offline tests of the verdict. Semantic Kernel is not needed."""

import unittest

from replay import judge

LOST = {"roles": ["assistant", "user", "assistant"], "instruction_kept": False}
KEPT = {"roles": ["system", "user", "assistant"], "instruction_kept": True}


class VerdictTest(unittest.TestCase):
    def test_lost_then_kept_passes(self):
        self.assertEqual(judge(LOST, KEPT), 0)

    def test_same_roles_on_both_sides_fails(self):
        self.assertEqual(judge(LOST, LOST), 1)
        self.assertEqual(judge(KEPT, KEPT), 1)

    def test_swapped_releases_fail(self):
        self.assertEqual(judge(KEPT, LOST), 1)

    def test_wrong_message_count_fails(self):
        untrimmed = {"roles": ["system"] + ["user", "assistant"] * 4, "instruction_kept": True}
        too_short = {"roles": ["user", "assistant"], "instruction_kept": False}
        self.assertEqual(judge(LOST, untrimmed), 1)
        self.assertEqual(judge(too_short, KEPT), 1)

    def test_system_role_without_the_instruction_fails(self):
        self.assertEqual(judge(LOST, {**KEPT, "instruction_kept": False}), 1)


if __name__ == "__main__":
    unittest.main()
