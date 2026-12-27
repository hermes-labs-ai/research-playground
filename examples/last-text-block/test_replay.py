"""Offline tests of the verdict and the probe's environment. LangChain is not needed."""

import unittest

from replay import DRAFT, FINAL, differences, probe_environment

DISCARD = {"error": "OutputParserException", "message": "(`stop_reason='schema_enforcement_failed'`). Discard this"}


def release(version, **changes):
    """Build the published result of one release, with some rows changed. None removes a row."""
    draft, final = {"value": DRAFT}, {"value": FINAL}
    rows = {
        "1.9.2": {"final": final, "draft_final": draft, "draft_failed": draft, "tool": draft, "tool_failed": draft},
        "1.9.3": {"final": final, "draft_final": final, "draft_failed": DISCARD, "tool": draft, "tool_failed": DISCARD},
    }[version]
    rows = {name: row for name, row in {**rows, **changes}.items() if row is not None}
    return {"version": version, "rows": rows}


OLD, NEW = release("1.9.2"), release("1.9.3")


class VerdictTest(unittest.TestCase):
    def test_published_result_passes(self):
        self.assertEqual(differences(OLD, NEW), [])

    def test_same_result_on_both_sides_fails(self):
        self.assertEqual(len(differences(OLD, OLD)), 3)
        self.assertEqual(len(differences(NEW, NEW)), 3)

    def test_swapped_releases_fail(self):
        self.assertEqual(len(differences(NEW, OLD)), 6)

    def test_failed_one_block_control_fails(self):
        wrong = {"value": DRAFT}
        self.assertEqual(differences(release("1.9.2", final=wrong), NEW), ["1.9.2 on 'final answer only'"])
        self.assertEqual(differences(OLD, release("1.9.3", final=wrong)), ["1.9.3 on 'final answer only'"])

    def test_failed_tool_call_control_fails(self):
        self.assertEqual(differences(release("1.9.2", tool=DISCARD), NEW), ["1.9.2 on 'tool call'"])
        self.assertEqual(differences(OLD, release("1.9.3", tool=DISCARD)), ["1.9.3 on 'tool call'"])

    def test_unrelated_exception_is_not_the_expected_one(self):
        for unrelated in (
            {"error": "APIConnectionError", "message": "Connection error."},
            {"error": "ValueError", "message": "stop_reason='schema_enforcement_failed'"},
            {"error": "OutputParserException", "message": "Invalid json output"},
        ):
            for name in ("draft_failed", "tool_failed"):
                with self.subTest(unrelated=unrelated, name=name):
                    self.assertEqual(len(differences(OLD, release("1.9.3", **{name: unrelated}))), 1)

    def test_missing_row_fails(self):
        for name in OLD["rows"]:
            with self.subTest(name=name):
                self.assertEqual(len(differences(release("1.9.2", **{name: None}), NEW)), 1)
                self.assertEqual(len(differences(OLD, release("1.9.3", **{name: None}))), 1)


class EnvironmentTest(unittest.TestCase):
    def test_settings_that_redirect_or_trace_are_removed(self):
        reader = {"ANTHROPIC_BASE_URL": "x", "anthropic_api_key": "x", "langsmith_tracing": "x",
                  "LANGCHAIN_API_KEY": "x", "https_proxy": "x", "ALL_PROXY": "x", "UNRELATED": "x"}
        self.assertEqual(probe_environment(reader), {"UNRELATED": "x", "NO_PROXY": "127.0.0.1"})


if __name__ == "__main__":
    unittest.main()
