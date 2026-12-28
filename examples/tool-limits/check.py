"""Is your tool's limit in its schema, and is it enforced? Run: python3 check.py my_tool.py

This runs your file and calls the tool with a bad value. Give the tool a
stand-in body that has no real effect. See my_tool.py for the format.
"""

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from typing import NamedTuple


class BrokenAdapter(Exception):
    """The adapter gave nothing to judge."""


class Result(NamedTuple):
    in_schema: bool  # as a rule, not as text in a description
    control: bool  # the good value ran the function exactly once, before and after the bad call
    received: list  # what the function received after the bad call
    errors: list  # the exception type raised by each call (good, bad, good again), or None


def resolve(node, root):
    """Follow local $ref links. Look through 'this or null' (Optional) and an allOf with one item (older Pydantic)."""
    for _ in range(20):
        if "$ref" in node:
            path = node["$ref"]
            if not path.startswith("#/"):
                raise BrokenAdapter(f"The schema uses {path!r}, and only local references are supported")
            target = root
            for part in path[2:].split("/"):
                target = target[part.replace("~1", "/").replace("~0", "~")]
            node = {**target, **{key: value for key, value in node.items() if key != "$ref"}}
            continue
        group = "allOf" if len(node.get("allOf", [])) == 1 else "anyOf"
        choices = [choice for choice in node.get(group, []) if choice != {"type": "null"}]
        if len(choices) != 1:
            return node
        node = {**choices[0], **{key: value for key, value in node.items() if key != group}}
    raise BrokenAdapter("The schema's references do not end")


def has_rule(schema, argument, limit):
    """Compare parsed keys. A limit written only as text, in any description, does not count."""
    try:
        schema = json.loads(json.dumps(schema))
        field = resolve(resolve(schema, schema)["properties"][argument], schema)
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        raise BrokenAdapter(f"build() must return a parameter schema with {argument!r} under 'properties' "
                            f"({type(error).__name__}: {error})") from error
    return all(key in field and field[key] == value for key, value in limit.items())


def attempt(call, arguments, seen):
    """Call the tool once. Return what the function received and the exception type."""
    seen.clear()
    try:
        call(dict(arguments))
    except KeyboardInterrupt:
        raise
    except BaseException as error:  # a tool may also stop a call with SystemExit or a cancellation
        return list(seen), type(error).__name__
    return list(seen), None


def measure(build, argument, limit, good, bad):
    """Build the tool, read its schema, then call it with the good, the bad and again the good arguments."""
    seen = []
    schema, call = build(seen)
    in_schema = has_rule(schema, argument, limit)
    if call is None:
        return Result(in_schema, False, [], [None, None, None])
    ran, good_error = attempt(call, good, seen)
    received, bad_error = attempt(call, bad, seen)
    again, again_error = attempt(call, good, seen)  # a call that works only once would look like a stopped one
    return Result(in_schema, ran == again == [good[argument]], received, [good_error, bad_error, again_error])


def enforcement(result):
    """Say what happened to the bad value."""
    if not result.control:
        return "NOT MEASURED"
    if result.received:
        return "ran with " + ", ".join(map(repr, result.received))
    return "stopped"


def exit_code(result):
    if not result.control:
        return 2
    return 0 if result.in_schema and enforcement(result) == "stopped" else 1


def load(path):
    """Run the adapter file and return its five settings."""
    if not path.is_file():
        raise BrokenAdapter(f"{path} is not a file")
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location("tool_adapter", path)
    if spec is None:
        raise BrokenAdapter(f"{path} is not a Python file")
    module = importlib.util.module_from_spec(spec)
    sys.modules["tool_adapter"] = module  # lets libraries look up the tool's type hints
    spec.loader.exec_module(module)
    missing = [name for name in ("ARGUMENT", "LIMIT", "GOOD", "BAD", "build") if not hasattr(module, name)]
    if missing:
        raise BrokenAdapter(f"{path} does not define {', '.join(missing)}")
    argument, limit, good, bad = module.ARGUMENT, module.LIMIT, module.GOOD, module.BAD
    if not isinstance(limit, dict) or not limit:
        raise BrokenAdapter('LIMIT must name a JSON Schema keyword, for example {"maximum": 12}')
    if argument not in good or argument not in bad or good[argument] == bad[argument]:
        raise BrokenAdapter(f"GOOD and BAD must hold different values for {argument!r}")
    if {**good, argument: None} != {**bad, argument: None}:
        raise BrokenAdapter(f"GOOD and BAD may differ only in {argument!r}, or something else could stop the call")
    return module.build, argument, limit, good, bad


def report(path):
    try:
        build, argument, limit, good, bad = load(path)
        result = measure(build, argument, limit, good, bad)
    except (BrokenAdapter, KeyboardInterrupt):
        raise
    except BaseException as error:
        raise BrokenAdapter(f"{path.name} failed with {type(error).__name__}: {error}") from error

    outcome = enforcement(result)
    good_error, bad_error, again_error = (f" ({error})" if error else "" for error in result.errors)
    enforced = {"stopped": f"yes, the function did not run{bad_error}", "NOT MEASURED": outcome}.get(
        outcome, f"no, the function {outcome}")
    print(f"{argument}: {json.dumps(limit)}")
    print(f"In the schema: {'yes, as a rule' if result.in_schema else 'no, not as a rule'}")
    print(f"Enforced: {enforced}")
    print(f"Control: {good[argument]!r} " + ("ran the function once, before and after the bad value" if result.control else
          f"did not run the function exactly once each time{good_error or again_error}"))
    return exit_code(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("adapter", type=Path, help="a Python file like my_tool.py")
    try:
        return report(parser.parse_args().adapter.resolve())
    except BrokenAdapter as reason:
        print(f"Could not check the tool. {reason}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
