"""Test one export at a time. Never import the generators."""

import itertools
import json
import unittest
from copy import deepcopy
from pathlib import Path

from read import read


def fixture(runtime, case):
    return json.loads(
        (Path(__file__).parent / "exports" / f"{runtime}-{case}.json").read_text()
    )


def span(group):
    return group["scopeSpans"][0]["spans"][0]


def attribute(group, key):
    return next(a for a in span(group)["attributes"] if a["key"] == key)["value"]


class TestWriter(unittest.TestCase):
    def test_evidence_and_order(self):
        for runtime in ("inspect", "goose"):

            def without_writer(case, runtime=runtime):
                data = fixture(runtime, case)
                attrs = span(data["resourceSpans"][-1])["attributes"]
                attrs.remove(next(a for a in attrs if a["key"] == "creator.attempt"))
                return data

            self.assertEqual(without_writer("before"), without_writer("after"))
            for case, writer in [("before", "A2"), ("after", "A1")]:
                data = fixture(runtime, case)
                groups = data["resourceSpans"]
                self.assertEqual(len(groups), 5)
                expected = read(data)
                self.assertEqual(expected["tickets"]["T52"]["creator"], writer)
                self.assertEqual(
                    expected["tickets"]["T52"]["creator_evidence"], ["0000000000000005"]
                )
                self.assertEqual(
                    {a: t["reply"] for a, t in expected["attempts"].items()},
                    {"A1": "Timeout", "A2": "Acknowledged"},
                )
                self.assertEqual(
                    {a: t["decision"] for a, t in expected["approvals"].items()},
                    {} if runtime == "goose" else {"A1": "approve", "A2": "approve"},
                )
                if runtime == "goose":
                    self.assertEqual(
                        expected["attempts"]["A1"]["execution"]["error"], "tool_error"
                    )
                    self.assertIsNone(expected["attempts"]["A2"]["execution"]["error"])
                for order in itertools.permutations(groups):
                    self.assertEqual(read({"resourceSpans": order}), expected)
                groups.append(deepcopy(groups[-1]))
                self.assertEqual(read(data), expected)
                self.assertEqual(read(data, view="effect"), read(without_writer(case)))
                self.assertEqual(
                    read(without_writer(case))["tickets"]["T52"]["creator"], "unknown"
                )
                del groups[-2:]
                self.assertEqual(read(data), read(fixture(runtime, case), view="calls"))
                self.assertEqual(read(data)["creation"], "unconfirmed")

    def test_bad_receipts(self):
        for runtime in ("inspect", "goose"):
            for key, wrong in [("action.id", "Q7"), ("service.name", "other")]:
                data = fixture(runtime, "before")
                last = data["resourceSpans"][-1]
                if key == "action.id":
                    attribute(last, key)["stringValue"] = wrong
                else:
                    last["resource"]["attributes"][0]["value"]["stringValue"] = wrong
                self.assertEqual(read(data)["creation"], "unconfirmed")
            data = fixture(runtime, "before")
            claims = data["resourceSpans"]
            original = deepcopy(claims[-1])
            attribute(claims[-1], "creator.attempt")["stringValue"] = "A3"
            self.assertEqual(read(data)["tickets"]["T52"]["creator"], "unknown")
            claims.append(original)
            with self.assertRaises(ValueError):
                read(data)
            span(claims[-1])["traceId"] = "2" * 32
            with self.assertRaisesRegex(ValueError, "one trace"):
                read(data)


if __name__ == "__main__":
    unittest.main()
