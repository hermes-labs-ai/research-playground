"""Offline tests of the check and the replay's verdict. No agent library is needed."""

import asyncio
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from check import BrokenAdapter, enforcement, exit_code, has_rule, load, measure
from replay import CONTROL, EXPECTED, judge, probe_environment

HERE = Path(__file__).resolve().parent
LIMIT = {"maximum": 12}
RULE = {"type": "integer", "maximum": 12}
TEXT_ONLY = {"type": "integer", "description": "at most 12, maximum: 12"}


def tool(field, body):
    """Build a stand-in library: one field schema, and what it does with a value."""
    def build(seen):
        return {"properties": {"seats": field}}, lambda arguments: body(arguments["seats"], seen)
    return build


def runs(value, seen):
    seen.append(value)


def stops(value, seen):
    if value > 12:
        raise ValueError("too many")
    seen.append(value)


def changes(value, seen):
    seen.append(min(value, 12))


def broken(value, seen):
    raise RuntimeError("never works")


def twice(value, seen):
    seen.extend([value, value])


def check(field, body):
    result = measure(tool(field, body), "seats", LIMIT, {"seats": 3}, {"seats": 999})
    return result.in_schema, enforcement(result), exit_code(result)


class MeasureTest(unittest.TestCase):
    def test_dropped_limit_is_flagged_on_both(self):
        self.assertEqual(check({"type": "integer"}, runs), (False, "ran with 999", 1))

    def test_in_schema_and_stopped_passes(self):
        self.assertEqual(check(RULE, stops), (True, "stopped", 0))

    def test_in_schema_but_run_is_flagged_on_enforcement(self):
        self.assertEqual(check(RULE, runs), (True, "ran with 999", 1))

    def test_stopped_but_not_in_schema_is_flagged_on_schema(self):
        self.assertEqual(check({"type": "integer"}, stops), (False, "stopped", 1))

    def test_failed_control_is_not_measured(self):
        for body in (broken, twice):
            self.assertEqual(check(RULE, body), (True, "NOT MEASURED", 2))

    def test_good_value_must_run_before_and_after_the_bad_one(self):
        for works in ([True, False, False], [False, False, True]):
            def build(seen, works=works):
                turns = iter(works)

                def call(arguments):
                    if not next(turns):
                        raise RuntimeError("used up")
                    seen.append(arguments["seats"])
                return {"properties": {"seats": RULE}}, call
            result = measure(build, "seats", LIMIT, {"seats": 3}, {"seats": 999})
            self.assertEqual((enforcement(result), exit_code(result)), ("NOT MEASURED", 2))

    def test_limit_only_as_text_is_not_a_rule(self):
        self.assertEqual(check(TEXT_ONLY, stops), (False, "stopped", 1))

    def test_changed_value_is_not_enforced(self):
        self.assertEqual(check(RULE, changes), (True, "ran with 12", 1))

    def test_every_way_of_stopping_a_call_counts(self):
        for error in (SystemExit, asyncio.CancelledError):
            def body(value, seen, error=error):
                if value > 12:
                    raise error
                seen.append(value)
            self.assertEqual(check(RULE, body), (True, "stopped", 0))

    def test_interrupting_the_check_still_works(self):
        def body(value, seen):
            raise KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            check(RULE, body)


class SchemaTest(unittest.TestCase):
    def found(self, field, limit=LIMIT, **rest):
        return has_rule({"properties": {"seats": field}, **rest}, "seats", limit)

    def test_local_reference_is_followed(self):
        self.assertTrue(self.found({"$ref": "#/$defs/Seats"}, **{"$defs": {"Seats": RULE}}))
        self.assertFalse(self.found({"$ref": "#/$defs/Seats"}, **{"$defs": {"Seats": TEXT_ONLY}}))

    def test_optional_value_is_read(self):
        self.assertTrue(self.found({"anyOf": [RULE, {"type": "null"}]}))
        self.assertFalse(self.found({"anyOf": [RULE, {"type": "string"}]}))

    def test_all_of_with_one_item_is_read(self):
        """Pydantic 2.8 writes an enum argument that has a description this way."""
        choices = {"$defs": {"Size": {"type": "string", "enum": ["half", "full"]}}}
        field = {"allOf": [{"$ref": "#/$defs/Size"}], "description": "table size"}
        self.assertTrue(self.found(field, {"enum": ["half", "full"]}, **choices))
        self.assertFalse(self.found(field, {"enum": ["half"]}, **choices))
        self.assertTrue(self.found({"anyOf": [field, {"type": "null"}]}, {"enum": ["half", "full"]}, **choices))

    def test_every_key_of_the_limit_is_needed(self):
        both = {"minimum": 1, "maximum": 12}
        self.assertTrue(self.found({"type": "integer", **both}, both))
        self.assertFalse(self.found({"type": "integer", "minimum": 1}, both))
        self.assertFalse(self.found({"type": "integer", "maximum": 12}, both))

    def test_other_value_or_keyword_does_not_match(self):
        self.assertFalse(self.found({"type": "integer", "maximum": 13}))
        self.assertFalse(self.found({"type": "integer", "exclusiveMaximum": 12}))

    def test_any_keyword_works(self):
        self.assertTrue(self.found({"pattern": "^R[0-9]+$"}, {"pattern": "^R[0-9]+$"}))
        self.assertTrue(self.found({"enum": ["half", "full"]}, {"enum": ["half", "full"]}))
        self.assertFalse(self.found({"type": "string"}, {"enum": ["half", "full"]}))

    def test_unusable_schema_is_an_error(self):
        for schema in ({}, None, {"properties": {"rows": RULE}}, {"properties": {"seats": {"$ref": "#/gone"}}},
                       {"properties": {"seats": {"$ref": "#/properties/seats"}}}):
            with self.assertRaises(BrokenAdapter):
                has_rule(schema, "seats", LIMIT)


class CommandTest(unittest.TestCase):
    def run_adapter(self, *changes):
        """Run check.py on my_tool.py, or on a copy with some text replaced."""
        text = (HERE / "my_tool.py").read_text(encoding="utf-8")
        for old, new in changes:
            self.assertIn(old, text)
            text = text.replace(old, new)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "adapter.py")
            path.write_text(text, encoding="utf-8")
            return subprocess.run([sys.executable, "-B", str(HERE / "check.py"), str(path if changes else HERE / "my_tool.py")],
                                  capture_output=True, text=True, check=False)

    def test_sample_passes(self):
        done = self.run_adapter()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("In the schema: yes, as a rule\nEnforced: yes, the function did not run (ValueError)", done.stdout)

    def test_removing_the_check_changes_only_enforcement(self):
        done = self.run_adapter(("if seats > 12:", "if False:"))
        self.assertEqual(done.returncode, 1, done.stderr)
        self.assertIn("In the schema: yes, as a rule\nEnforced: no, the function ran with 999", done.stdout)

    def test_limit_only_as_text_exits_1(self):
        done = self.run_adapter(('"type": "integer", "maximum": 12', '"type": "integer", "description": "at most 12"'))
        self.assertEqual(done.returncode, 1, done.stderr)
        self.assertIn("In the schema: no, not as a rule\nEnforced: yes", done.stdout)

    def test_cancelled_build_exits_2(self):
        done = self.run_adapter(("    def reserve(seats):", "    import asyncio\n    raise asyncio.CancelledError\n\n    def reserve(seats):"))
        self.assertEqual(done.returncode, 2)
        self.assertIn("Could not check the tool.", done.stderr)

    def test_broken_control_exits_2(self):
        done = self.run_adapter(("if seats > 12:", "if True:"))
        self.assertEqual(done.returncode, 2)
        self.assertIn("Enforced: NOT MEASURED", done.stdout)

    def test_adapter_that_works_only_once_exits_2(self):
        done = self.run_adapter(("    def reserve(seats):\n", "    replies = iter([1])\n\n    def reserve(seats):\n        next(replies)\n"))
        self.assertEqual(done.returncode, 2)
        self.assertIn("Enforced: NOT MEASURED", done.stdout)
        self.assertIn("(StopIteration)", done.stdout)

    def test_unusable_adapter_exits_2(self):
        for change in (("LIMIT =", "LIMITS ="), ("def build(seen):", "import absent_package\n\n\ndef build(seen):"),
                       ('{"maximum": 12}  #', "{}  #"), ("def build(seen):", "raise SystemExit(0)\n\n\ndef build(seen):"),
                       ('BAD = {"seats": 999}', 'BAD = {"seats": 999, "extra": 1}'), ('BAD = {"seats": 999}', "BAD = GOOD")):
            done = self.run_adapter(change)
            self.assertEqual(done.returncode, 2, change)
            self.assertIn("Could not check the tool.", done.stderr)

    def test_missing_file_is_an_error(self):
        with self.assertRaises(BrokenAdapter):
            load(HERE / "absent.py")


def rows(table=EXPECTED):
    return [[library, "1.0", way, in_schema, outcome] for (library, way), (in_schema, outcome) in table.items()]


class ReplayTest(unittest.TestCase):
    def test_expected_table_passes(self):
        self.assertEqual(judge(rows()), 0)

    def test_missing_or_repeated_row_fails(self):
        for index in range(len(EXPECTED)):
            table = rows()
            del table[index]
            self.assertEqual(judge(table), 1)
        self.assertEqual(judge(rows() + rows()[:1]), 1)

    def test_altered_row_fails(self):
        for index in range(len(EXPECTED)):
            in_schema, outcome = rows(), rows()
            in_schema[index][3] = not in_schema[index][3]
            outcome[index][4] = "NOT MEASURED"
            self.assertEqual((judge(in_schema), judge(outcome)), (1, 1))

    def test_no_limit_control_fails(self):
        self.assertEqual(judge(rows(CONTROL)), 1)

    def test_keys_and_proxies_do_not_reach_the_probe(self):
        reader = {"PATH": "x", "OPENAI_API_KEY": "secret", "https_proxy": "secret", "DSPY_CACHEDIR": "secret"}
        passed = probe_environment(reader, "home")
        self.assertEqual(passed["PATH"], "x")
        self.assertNotIn("secret", passed.values())
        self.assertFalse([name for name in passed if name.upper().endswith(("_API_KEY", "_PROXY"))])


if __name__ == "__main__":
    unittest.main()
