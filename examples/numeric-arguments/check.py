"""Check one flat tool definition and, optionally, a saved call. Python 3.10+."""

import argparse
import json
from decimal import Decimal, InvalidOperation
from pathlib import Path
import sys


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate key")
    return obj


def reject_constant(_):
    raise ValueError("non-JSON number")


def decode(text):
    return json.loads(
        text,
        object_pairs_hook=unique,
        parse_constant=reject_constant,
        parse_float=Decimal,
        parse_int=Decimal,
    )


def matches(value, kind):
    if kind == "string":
        return isinstance(value, str)
    if kind == "boolean":
        return isinstance(value, bool)
    return (
        isinstance(value, Decimal)
        and value.is_finite()
        and (kind == "number" or value == value.to_integral_value())
    )


def check(record):
    """Accept a record from decode(). Return issues without echoing user data."""
    if set(record) not in ({"tool"}, {"tool", "tool_calls"}):
        raise ValueError("expected tool and optional tool_calls")
    tool = record["tool"]
    name = tool["function"]["name"]
    params = tool["function"]["parameters"]
    fields = params["properties"]
    required = params.get("required", [])
    if (
        tool["type"] != "function"
        or not isinstance(name, str)
        or not name.strip()
        or params["type"] != "object"
        or not isinstance(fields, dict)
        or not fields
        or not isinstance(required, list)
        or len(set(required)) != len(required)
        or not set(required) <= fields.keys()
    ):
        raise ValueError("unsupported definition")

    aliases = {"int": "integer", "float": "number"}
    issues = []
    types = {}
    for i, (key, spec) in enumerate(fields.items(), 1):
        kind = spec["type"]
        if kind in aliases:
            issues.append(f"field {i}: review {kind} → {aliases[kind]}")
            kind = aliases[kind]
        if kind not in ("number", "integer", "boolean", "string"):
            raise ValueError("unsupported field")
        types[key] = kind
    if "tool_calls" not in record:
        return issues

    calls = record["tool_calls"]
    if not isinstance(calls, list):
        raise ValueError("expected a list")
    if len(calls) != 1:
        return issues + ["expected one call"]
    call = calls[0]["function"]
    if call["name"] != name:
        return issues + ["different tool selected"]
    args = call["arguments"]
    if isinstance(args, str):
        args = decode(args)
    if not isinstance(args, dict):
        raise ValueError("expected argument object")
    if args.keys() - fields.keys():
        issues.append("undeclared argument")
    for i, (key, kind) in enumerate(types.items(), 1):
        if key not in args:
            if key in required:
                issues.append(f"field {i}: required value missing")
        elif not matches(args[key], kind):
            issues.append(f"field {i}: expected {kind}")
    return issues


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "path", nargs="?", type=Path, help="one local record, or - for stdin"
    )
    path = cli.parse_args().path
    try:
        if path is None:
            sample = decode(Path(__file__).with_name("replay.json").read_text("utf-8"))
            for label in ("before", "after"):
                issues = check(sample[label])
                print(label, "·", " / ".join(issues) if issues else "field types match")
            return 0
        record = decode(
            sys.stdin.read() if str(path) == "-" else path.read_text("utf-8")
        )
        issues = check(record)
        print("definition + call" if "tool_calls" in record else "definition only")
        print("\n".join(issues) if issues else "no field type issues found")
        return int(bool(issues))
    except (OSError, ValueError, KeyError, TypeError, InvalidOperation, RecursionError):
        print(
            "Cannot check this input. See README.md for the supported format.",
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    sys.exit(main())
