"""Check saved requests and outputs, the portable scorer and browser exercise."""

import json
import unittest
from collections import Counter
from pathlib import Path

from replay import CASES, YEARS, app, outcomes, question
from score import assess, replay
from trial import requests


class TestReplay(unittest.TestCase):
    def test_records(self):
        failures = Counter()
        seen = set()
        source = Path(__file__).with_name("calls.jsonl")
        for row, (_, body) in zip(replay(source), requests(), strict=True):
            request = json.loads(body)
            model, case, wording, order, example = (
                row[k] for k in ("model", "case", "wording", "order", "example")
            )
            case = case.title()
            key = model, case, wording, order
            seen.add((*key, example))
            target, _, expected = CASES[case]
            self.assertEqual(request["messages"][0]["content"], question(case, wording))
            self.assertEqual(
                request["tools"][int(order == "last")]["function"]["name"], target
            )
            for tool in request["tools"]:
                field = tool["function"]["parameters"]["properties"]["date"]
                suffix = "" if example == "none" else f" Example: {example}-01-01."
                self.assertEqual(
                    field["description"], "Date in YYYY-MM-DD format." + suffix
                )
            self.assertTrue(row["name"])
            (call,) = row["message"]["tool_calls"]
            self.assertEqual(call["function"]["name"], target)
            date = outcomes(*key)[("none", "2022", "2024").index(example)]
            self.assertEqual(call["function"]["arguments"], {"date": date})
            self.assertEqual(row["exact"], date == expected)
            if date != expected:
                self.assertEqual(
                    (model, wording, date[:4]), ("qwen3.5:0.8b", "relative", "2024")
                )
                failures[case, example] += 1
        self.assertEqual(len(seen), 96)
        self.assertEqual(len(YEARS), 32)
        expected_failures = {(case, "2024"): 2 for case in CASES}
        expected_failures["Visit", "2022"] = 2
        self.assertEqual(failures, expected_failures)

    def test_score_boundaries(self):
        target, date = "schedule_pickup", "2027-03-18"
        call = {"function": {"name": target, "arguments": {"date": date}}}
        for calls in (
            [],
            [call, call],
            [None],
            [{"function": {"name": "cancel_pickup"}}],
        ):
            self.assertEqual(
                assess({"tool_calls": calls}, target, date), (False, False)
            )
        for args in ({}, {"date": date, "extra": 1}, {"date": "2024-03-18"}):
            call["function"]["arguments"] = args
            self.assertEqual(
                assess({"tool_calls": [call]}, target, date), (True, False)
            )

    def test_opening_example(self):
        out, controls = app.run()
        self.assertTrue(out)
        key = tuple(controls[k].value for k in ("model", "case", "wording", "order"))
        self.assertEqual(outcomes(*key), ["2027-03-18", "2027-03-18", "2024-03-18"])


if __name__ == "__main__":
    unittest.main()
