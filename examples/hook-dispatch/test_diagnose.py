import io
import json
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import diagnose

ROOT = Path(__file__).resolve().parent
FIXTURES = ROOT / "fixtures"


def fixture(name):
    return json.loads((FIXTURES / name).read_bytes())


class Diagnostic(unittest.TestCase):
    def test_commands(self):
        cases = [
            (["hook", "skipped.json"], 1, "Hook silently skipped"),
            (["hook", "working.json"], 0, "BLOCK OBSERVED"),
            (["tools", "before.json", "after.json"], 1, "Tool metadata changed"),
            (["tools", "before.json", "before.json"], 0, "MATCH"),
            (["hook", "missing.json"], 2, "invalid or incomplete evidence"),
        ]
        for args, exit_code, message in cases:
            with self.subTest(args=args):
                run = subprocess.run(
                    [sys.executable, "-I", "-B", ROOT / "diagnose.py", *args],
                    cwd=FIXTURES,
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                self.assertEqual(run.returncode, exit_code)
                self.assertIn(message, run.stdout + run.stderr)

    def run_input(self, command, *inputs):
        data = [
            item if isinstance(item, bytes) else json.dumps(item).encode()
            for item in inputs
        ]
        argv = ["diagnose.py", command, *[str(i) for i in range(len(inputs))]]
        output = io.StringIO()
        with (
            patch.object(sys, "argv", argv),
            patch.object(Path, "read_bytes", side_effect=data),
            redirect_stdout(output),
            redirect_stderr(output),
        ):
            try:
                status = diagnose.main()
            except SystemExit as exc:
                status = exc.code
        return status, output.getvalue()

    def test_discovery_holds(self):
        for field, value in [
            ("trustStatus", "untrusted"),
            ("trustStatus", "modified"),
            ("enabled", False),
            ("enabled", 1),
            ("async", True),
            ("matcher", "partial"),
            ("handlerType", "other"),
            ("source", "other"),
            ("command", "unexpected"),
            ("sourcePath", "relative"),
            ("eventName", "other"),
            ("pluginId", "other"),
        ]:
            with self.subTest(field=field, value=value):
                profile = fixture("working.json")
                profile["inventory"]["result"]["data"][0]["hooks"][0][field] = value
                status, output = self.run_input("hook", profile)
                self.assertEqual(status, 1)
                self.assertNotIn("BLOCK OBSERVED", output)

    def test_inventory_scope(self):
        for field, value in [
            ("cwd", "/other"),
            ("warnings", ["warning"]),
            ("errors", ["error"]),
            ("hooks", []),
        ]:
            with self.subTest(field=field):
                profile = fixture("skipped.json")
                profile["inventory"]["result"]["data"][0][field] = value
                status, output = self.run_input("hook", profile)
                self.assertEqual(status, 1)
                self.assertNotIn("silently skipped", output)

    def test_duplicate_hook(self):
        profile = fixture("working.json")
        hooks = profile["inventory"]["result"]["data"][0]["hooks"]
        hooks.append(hooks[0])
        self.assertEqual(self.run_input("hook", profile)[0], 1)

    def test_warning_distinguishes_skip(self):
        for field in ("hookWarning", "trustWarning"):
            profile = fixture("skipped.json")
            profile["dispatch"][field] = True
            status, output = self.run_input("hook", profile)
            self.assertEqual(status, 1)
            self.assertIn("Hook skipped", output)
            self.assertNotIn("silently", output)

    def test_config_only_is_insufficient(self):
        for changes in [
            {"checkerCalls": 0, "decision": None},
            {"receiverCalls": 1},
            {"checkerCalls": 2},
            {"decision": None},
        ]:
            with self.subTest(changes=changes):
                profile = fixture("working.json")
                profile["dispatch"].update(changes)
                self.assertEqual(self.run_input("hook", profile)[0], 1)

    def test_bad_trace(self):
        for field, value in [
            ("complete", False),
            ("control", "pass"),
            ("checkerCalls", False),
            ("receiverCalls", -1),
            ("receiverCalls", 0.5),
            ("decision", "block"),
            ("hookWarning", None),
        ]:
            with self.subTest(field=field):
                profile = fixture("skipped.json")
                profile["dispatch"][field] = value
                self.assertEqual(self.run_input("hook", profile)[0], 2)

    def test_catalog_changes(self):
        before, after = fixture("before.json"), fixture("after.json")
        status, output = self.run_input("tools", after, before)
        self.assertEqual(status, 1)
        report, _ = json.JSONDecoder().raw_decode(output)
        self.assertEqual(report["removed"], ["sunrise"])
        self.assertEqual(report["changed"], {"forecast": ["description"]})
        self.assertNotIn("tomorrow", output)

    def test_catalog_order(self):
        before, after = fixture("after.json"), fixture("after.json")
        after["result"]["tools"].reverse()
        self.assertEqual(self.run_input("tools", before, after)[0], 0)

    def test_catalog_types_and_arrays(self):
        for left, right in [(True, 1), ([1, 2], [2, 1]), ("1", 1)]:
            with self.subTest(left=left, right=right):
                before, after = fixture("before.json"), fixture("before.json")
                before["result"]["tools"][0]["annotations"] = left
                after["result"]["tools"][0]["annotations"] = right
                self.assertEqual(self.run_input("tools", before, after)[0], 1)

    def test_invalid_catalog(self):
        before = fixture("before.json")
        page = before["result"]
        for changes in [
            {"server": "another"},
            {"nextCursor": "more"},
            {"resultType": "partial"},
            {"tools": page["tools"] * 2},
            {"tools": [{"name": "forecast"}]},
            {"tools": {}},
            {"error": {}},
        ]:
            with self.subTest(changes=changes):
                self.assertEqual(self.run_input("tools", before, page | changes)[0], 2)

    def test_invalid_json(self):
        for data in (b'{"a":1,"a":2}', b'{"a":NaN}', b"\xff", b"{}"):
            self.assertEqual(self.run_input("hook", data)[0], 2)
            self.assertEqual(
                self.run_input("tools", fixture("before.json"), data)[0], 2
            )


if __name__ == "__main__":
    unittest.main()
