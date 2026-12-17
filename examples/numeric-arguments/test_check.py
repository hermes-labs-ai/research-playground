import json
from pathlib import Path
import subprocess
import sys
import unittest

from check import check, decode


HERE = Path(__file__).resolve().parent
REPLAY = (HERE / "replay.json").read_text("utf-8")


def run(text):
    return subprocess.run(
        [sys.executable, str(HERE / "check.py"), "-"],
        text=True,
        capture_output=True,
        input=text,
    )


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.item = json.loads(REPLAY)["after"]
        self.call = self.item["tool_calls"][0]["function"]
        self.params = self.item["tool"]["function"]["parameters"]

    def issues(self):
        return check(decode(json.dumps(self.item)))

    def test_one_response_only_two_type_changes(self):
        data = json.loads(REPLAY)
        before = data["before"]
        props = before["tool"]["function"]["parameters"]["properties"]
        self.assertEqual(props["parcels"]["type"], "int")
        self.assertEqual(props["weight_kg"]["type"], "float")
        props["parcels"]["type"] = "integer"
        props["weight_kg"]["type"] = "number"
        self.assertEqual(before["tool"], self.item["tool"])
        self.assertEqual(
            before["tool_calls"][0]["function"]["arguments"],
            dict(parcels="3", weight_kg="2.5", postal_code="02139"),
        )
        self.assertEqual(
            self.call["arguments"], dict(parcels=3, weight_kg=2.5, postal_code="02139")
        )
        self.assertEqual(self.issues(), [])
        self.assertEqual(len(check(decode(REPLAY)["before"])), 4)

    def test_numeric_boundaries_and_identifiers(self):
        for key, value, result in [
            ("parcels", True, "field 1: expected integer"),
            ("parcels", 3.5, "field 1: expected integer"),
            ("parcels", 3.0, None),
            ("weight_kg", False, "field 2: expected number"),
            ("weight_kg", 2, None),
            ("postal_code", 2139, "field 3: expected string"),
        ]:
            with self.subTest(key=key, value=value):
                self.call["arguments"] = {
                    **json.loads(REPLAY)["after"]["tool_calls"][0]["function"][
                        "arguments"
                    ],
                    key: value,
                }
                self.assertEqual(self.issues(), [result] if result else [])

    def test_json_text_and_decimal_precision(self):
        self.call["arguments"] = json.dumps(self.call["arguments"])
        self.assertFalse(self.issues())
        self.call["arguments"] = self.call["arguments"].replace(
            '"parcels": 3', '"parcels": 3.0000000000000000001'
        )
        self.assertEqual(self.issues(), ["field 1: expected integer"])

    def test_fields_and_cardinality(self):
        del self.call["arguments"]["weight_kg"]
        self.assertEqual(self.issues(), ["field 2: required value missing"])
        self.params["required"].remove("weight_kg")
        self.assertFalse(self.issues())
        self.call["arguments"]["private"] = "hidden"
        self.assertEqual(self.issues(), ["undeclared argument"])
        self.call["name"] = "wrong"
        self.assertEqual(self.issues(), ["different tool selected"])
        self.item["tool_calls"] *= 2
        self.assertEqual(self.issues(), ["expected one call"])
        self.item["tool_calls"].clear()
        self.assertEqual(self.issues(), ["expected one call"])

    def test_definition_only_and_private_input(self):
        del self.item["tool_calls"]
        result = run(json.dumps(self.item))
        self.assertEqual(result.returncode, 0)
        self.assertIn("definition only", result.stdout)
        self.params["properties"]["private_field"] = {"type": "float"}
        result = run(json.dumps(self.item))
        self.assertEqual(result.returncode, 1)
        self.assertIn("field 4", result.stdout)
        self.assertNotIn("private_field", result.stdout + result.stderr)

    def test_bad_inputs_never_print_contents(self):
        for text in [
            '{"private":1,"private":2}',
            '{"private":NaN}',
            "private",
            "[]",
            json.dumps(self.item).replace('"number"', '["number","private"]'),
            json.dumps(self.item).replace('"integer"', '"private"'),
        ]:
            result = run(text)
            self.assertEqual(result.returncode, 2)
            self.assertNotIn("private", result.stdout + result.stderr)
