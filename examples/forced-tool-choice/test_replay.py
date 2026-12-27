"""Offline tests of the verdict and the probe's environment. LangChain is not needed."""

import unittest

from replay import judge, probe_environment


def request(choice=None, thinking="enabled"):
    body = {"tools": [{"name": "look_up"}]}
    if thinking:
        body["thinking"] = {"type": thinking}
    if choice:
        body["tool_choice"] = {"type": choice}
    return body


SENT = {"forced": request("any"), "auto": request("auto"), "warnings": []}
LEFT_OUT = {"forced": request(), "auto": request("auto"), "warnings": ["tool_choice is forced"]}


class VerdictTest(unittest.TestCase):
    def test_sent_then_left_out_passes(self):
        self.assertEqual(judge(SENT, LEFT_OUT), 0)

    def test_same_result_on_both_sides_fails(self):
        self.assertEqual(judge(SENT, SENT), 1)
        self.assertEqual(judge(LEFT_OUT, LEFT_OUT), 1)

    def test_swapped_releases_fail(self):
        self.assertEqual(judge(LEFT_OUT, SENT), 1)

    def test_missing_auto_control_fails(self):
        self.assertEqual(judge({**SENT, "auto": request()}, LEFT_OUT), 1)
        self.assertEqual(judge(SENT, {**LEFT_OUT, "auto": request()}), 1)

    def test_missing_thinking_fails(self):
        self.assertEqual(judge({**SENT, "forced": request("any", thinking=None)}, LEFT_OUT), 1)
        self.assertEqual(judge(SENT, {**LEFT_OUT, "forced": request(thinking=None)}), 1)

    def test_missing_tool_fails(self):
        self.assertEqual(judge(SENT, {**LEFT_OUT, "forced": {"thinking": {"type": "enabled"}}}), 1)

    def test_choice_dropped_without_a_warning_fails(self):
        self.assertEqual(judge(SENT, {**LEFT_OUT, "warnings": []}), 1)

    def test_warning_while_still_sending_fails(self):
        self.assertEqual(judge({**SENT, "warnings": ["tool_choice is forced"]}, LEFT_OUT), 1)


class EnvironmentTest(unittest.TestCase):
    def test_settings_that_redirect_or_trace_are_removed(self):
        reader = {"ANTHROPIC_PROXY": "x", "langsmith_tracing": "x", "LANGCHAIN_API_KEY": "x",
                  "https_proxy": "x", "UNRELATED": "x"}
        self.assertEqual(probe_environment(reader), {"UNRELATED": "x", "NO_PROXY": "127.0.0.1"})


if __name__ == "__main__":
    unittest.main()
