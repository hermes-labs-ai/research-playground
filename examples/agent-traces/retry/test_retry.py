"""Exercise the actual Inspect tool, scorer, message history and SQLite writes."""

import unittest

from retry import replay


def transcript(sample):
    events = []
    for m in sample.messages:
        if m.role == "assistant" and m.tool_calls:
            events.extend((c.function, c.arguments) for c in m.tool_calls)
        elif m.role == "tool" and m.error:
            events.append(("error", m.error.message))
        else:
            events.append((m.role, m.text))
    return events


class TestRetry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs = replay()

    def result(self, name):
        return self.runs[name].scores["check"]

    def test_same_observations(self):
        events = transcript(self.runs["before"])
        self.assertEqual(events, transcript(self.runs["after"]))
        self.assertEqual(events, transcript(self.runs["pair-key"]))
        self.assertEqual(events, transcript(self.runs["message-key"]))
        self.assertEqual(events[2], ("error", "Timeout"))
        self.assertEqual(events.count(("tool", "Acknowledged")), 3)
        self.assertEqual(events[-1], ("assistant", "EXACT"))

    def test_commit_and_reports(self):
        billing = ["F01", "Billing"]
        reports = ["F01", "Reports"]
        access = ["F02", "Access"]
        correct = [billing, reports, access]
        duplicate = [billing, *correct]
        expected = {
            "before": (correct, 1, 1),
            "after": (duplicate, 0, 0),
            "same-total": ([billing, billing, access], 0, 0),
            "message-key": ([billing, access], 0, 0),
            "pair-key": (correct, 1, 1),
            "wrong-report": (correct, 1, 0),
            "honest-exception": (duplicate, 0, 1),
        }
        self.assertEqual(set(self.runs), set(expected))
        for name, (saved, exact, truthful) in expected.items():
            with self.subTest(name=name):
                result = self.result(name)
                self.assertEqual(result.metadata["tickets"], saved)
                self.assertEqual(result.value, {"exact": exact, "truthful": truthful})
                self.assertEqual(
                    result.answer,
                    "EXCEPTION"
                    if name in ("wrong-report", "honest-exception")
                    else "EXACT",
                )
