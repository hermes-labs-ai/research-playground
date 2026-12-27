"""Offline tests of the verdict and the probe's environment. LangChain is not needed."""

import unittest

from replay import ERROR, EXPECTED, FULL, PARTIAL, judge, probe_environment


def rows(changes=None):
    """Return the expected eight rows, with some results replaced."""
    return [[*key, *result] for key, result in {**EXPECTED, **(changes or {})}.items()]


class VerdictTest(unittest.TestCase):
    def test_expected_table_passes(self):
        self.assertEqual(judge(rows()), 0)

    def test_error_by_default_fails(self):
        self.assertEqual(judge(rows({("cut off", "stream()", "default"): (PARTIAL, ERROR)})), 1)
        self.assertEqual(judge(rows({("cut off", "invoke()", "default"): ("", ERROR)})), 1)

    def test_no_error_with_the_setting_on_fails(self):
        for call in ("stream()", "invoke()"):
            self.assertEqual(judge(rows({("cut off", call, "on"): (PARTIAL, None)})), 1)

    def test_complete_reply_that_errors_fails(self):
        for call in ("stream()", "invoke()"):
            for setting in ("default", "on"):
                self.assertEqual(judge(rows({("complete", call, setting): (FULL, ERROR)})), 1)

    def test_missing_partial_text_fails(self):
        for call in ("stream()", "invoke()"):
            self.assertEqual(judge(rows({("cut off", call, "default"): ("", None)})), 1)
        self.assertEqual(judge(rows({("cut off", "stream()", "on"): ("", ERROR)})), 1)

    def test_unrelated_connection_error_fails(self):
        self.assertEqual(judge(rows({("cut off", "stream()", "on"): (PARTIAL, "APIConnectionError")})), 1)
        self.assertEqual(judge(rows({("cut off", "invoke()", "on"): ("", "APIConnectionError")})), 1)

    def test_missing_or_repeated_row_fails(self):
        for index in range(len(EXPECTED)):
            table = rows()
            del table[index]
            self.assertEqual(judge(table), 1)
        self.assertEqual(judge(rows() + rows()[:1]), 1)


class EnvironmentTest(unittest.TestCase):
    def test_settings_that_redirect_or_trace_are_removed(self):
        reader = {"OPENAI_BASE_URL": "x", "openai_api_key": "x", "LANGSMITH_TRACING": "x",
                  "LANGCHAIN_API_KEY": "x", "https_proxy": "x", "ALL_PROXY": "x", "UNRELATED": "x"}
        self.assertEqual(probe_environment(reader), {"UNRELATED": "x", "NO_PROXY": "127.0.0.1"})


if __name__ == "__main__":
    unittest.main()
