"""Check the exact lines readers see. Run: python3 -m unittest test_replay.py"""

from pathlib import Path
import subprocess
import sys
import unittest

HERE = Path(__file__).parent

TABLE = """call  needed tool        selected tool      outcome
1     get_quote          get_quote          {first}
2     get_market_status  {second:<19}ok"""


def run(*args):
    result = subprocess.run(
        [sys.executable, "-B", str(HERE / "replay.py"), *args],
        capture_output=True, text=True, check=True,
    )
    return result.stdout


class TestReplay(unittest.TestCase):
    def test_original_trace(self):
        out = run()
        self.assertIn(TABLE.format(first="error: timeout", second="get_market_status"), out)
        self.assertTrue(out.endswith(
            "Right tool picked:       2/2 = 1.0\n"
            "Call returned a result:  1/2 = 0.5\n"
        ))

    def test_change_tool_moves_only_the_pick(self):
        out = run("--change", "tool")
        self.assertIn(TABLE.format(first="error: timeout", second="get_news"), out)
        self.assertTrue(out.endswith(
            "Right tool picked:       1/2 = 0.5  (was 2/2 = 1.0)\n"
            "Call returned a result:  1/2 = 0.5  (unchanged)\n"
        ))

    def test_change_outcome_moves_only_the_result(self):
        out = run("--change", "outcome")
        self.assertIn(TABLE.format(first="ok", second="get_market_status"), out)
        self.assertTrue(out.endswith(
            "Right tool picked:       2/2 = 1.0  (unchanged)\n"
            "Call returned a result:  2/2 = 1.0  (was 1/2 = 0.5)\n"
        ))

    def test_trace_file_is_not_edited(self):
        before = (HERE / "trace.json").read_bytes()
        run("--change", "tool")
        run("--change", "outcome")
        self.assertEqual(before, (HERE / "trace.json").read_bytes())


if __name__ == "__main__":
    unittest.main()
