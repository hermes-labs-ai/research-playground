"""Test check.py offline with saved name lists. Only the standard library is needed."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from check import unmatched

HERE = Path(__file__).resolve().parent
TWO = ["files_delete_file", "files_read_file", "notes_list_notes"]


def run(path):
    done = subprocess.run([sys.executable, "-B", str(HERE / "check.py"), str(path)],
                          capture_output=True, text=True, check=False)
    return done.returncode, done.stdout + done.stderr


class Command(unittest.TestCase):
    def check(self, content):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "names.json")
            path.write_bytes(content if isinstance(content, bytes) else json.dumps(content).encode())
            code, output = run(path)
        self.assertNotIn("Traceback", output)
        return code, output

    def test_samples(self):
        for name, expected in (("one-server", 0), ("two-servers", 1), ("corrected", 0), ("deep-agent", 0)):
            with self.subTest(name):
                code, output = run(HERE / "samples" / f"{name}.json")
                self.assertEqual(code, expected, output)

    def test_names_the_unmatched_rule_and_a_close_tool(self):
        _, output = run(HERE / "samples" / "two-servers.json")
        self.assertIn('"delete_file" matches no tool. Close name: "files_delete_file"', output)

    def test_every_unmatched_rule_is_named(self):
        code, output = self.check({"rules": ["delete_file", "files_read_file", "zzz"], "tools": TWO})
        self.assertEqual(code, 1, output)
        self.assertIn('"delete_file" matches no tool', output)
        self.assertIn('"zzz" matches no tool.\n', output)
        self.assertNotIn('"files_read_file" matches no tool', output)

    def test_matching_is_exact(self):
        # The last one looks the same but has a Cyrillic letter.
        for rule in ("Files_delete_file", " files_delete_file", "files_delete_file ", "files_delete_file\n",
                     "files_d\u0435lete_file"):
            with self.subTest(rule):
                code, output = self.check({"rules": [rule], "tools": TWO})
                self.assertEqual(code, 1, output)
                self.assertIn(json.dumps(rule), output)

    def test_false_asks_for_no_approval(self):
        code, output = self.check({"rules": {"files_delete_file": True, "old_tool": False}, "tools": TWO})
        self.assertEqual(code, 0, output)
        self.assertIn('"old_tool" matches no tool, but it is set to false', output)

    def test_a_rule_can_hold_settings(self):
        for rule, expected in (("files_delete_file", 0), ("delete_file", 1)):
            rules = {rule: {"allowed_decisions": ["approve", "reject"]}}
            self.assertEqual(self.check({"rules": rules, "tools": TWO})[0], expected)

    def test_repeated_names(self):
        self.assertEqual(self.check({"rules": ["a", "a"], "tools": ["a", "a"]})[0], 0)
        code, output = self.check({"rules": ["b", "b"], "tools": ["a", "a"]})
        self.assertEqual(code, 1)
        self.assertEqual(output.count('"b" matches no tool'), 1)

    def test_cannot_decide(self):
        good = {"rules": ["a"], "tools": ["a"]}
        for content in (
            {**good, "tools": []}, {**good, "rules": []}, {**good, "rules": {}}, {**good, "rules": {"a": False}},
            {"rules": ["a"]}, {"tools": ["a"]}, {**good, "interrupt_on": ["b"]}, [], None, "a",
            {**good, "tools": "a"}, {**good, "rules": "a"}, {**good, "tools": {"a": True}}, {**good, "tools": None},
            {**good, "tools": ["a", 1]}, {**good, "tools": ["a", None]}, {**good, "tools": [["a"]]},
            {**good, "rules": ["a", 1]}, {**good, "rules": ["a", ""]}, {**good, "tools": ["a", " "]},
            {**good, "rules": {"a": None}}, {**good, "rules": {"a": "false"}}, {**good, "rules": {"a": 0}},
            b"", b"{", b"\xff\xfe", b"[" * 100_000,
            b'{"rules": {"a": true, "a": false}, "tools": ["a"]}', b'{"rules": ["b"], "rules": ["a"], "tools": ["a"]}',
        ):
            with self.subTest(str(content)[:60]):
                code, output = self.check(content)
                self.assertEqual(code, 2, output)
                self.assertIn("Cannot decide: ", output)

    def test_unreadable(self):
        for path in (HERE / "samples" / "missing.json", HERE / "samples"):
            code, output = run(path)
            self.assertEqual(code, 2)
            self.assertIn("Cannot decide: the file cannot be read", output)


class Function(unittest.TestCase):
    def test_returns_the_unmatched_names(self):
        self.assertEqual(unmatched({"delete_file": True}, TWO), ["delete_file"])
        self.assertEqual(unmatched(["b", "files_read_file", "a", "b"], TWO), ["b", "a"])
        self.assertEqual(unmatched({"files_delete_file": True}, TWO), [])

    def test_accepts_the_forms_a_program_has(self):
        # tools_by_name maps each name to its tool. A rule can be a dict of settings.
        self.assertEqual(unmatched({"a": {"allowed_decisions": ["approve"]}}, {"a": object()}), [])
        self.assertEqual(unmatched({"b"}, (name for name in "ab")), [])

    def test_leaves_out_rules_set_to_false(self):
        self.assertEqual(unmatched({"files_delete_file": True, "old_tool": False}, TWO), [])

    def test_refuses_what_it_cannot_check(self):
        for rules, tools in (("a", ["a"]), (["a"], "a"), ([], ["a"]), (["a"], []), (["a"], None), (None, ["a"]),
                             ({"a": False}, ["a"]), (["a"], [object()]), ([b"a"], ["a"]), (b"a", ["a"])):
            with self.subTest(rules=rules, tools=tools), self.assertRaises(ValueError):
                unmatched(rules, tools)


if __name__ == "__main__":
    unittest.main()
