"""Check that every approval rule names a tool the agent has.

Exit 0: every rule name matches a tool. Exit 1: at least one matches none. Exit 2: the check cannot decide.
The file holds {"rules": [...] or {"name": true}, "tools": [...]}. No tool is called.
"""
import argparse
import difflib
import json
import sys
from collections.abc import Iterable, Mapping
from pathlib import Path


def names(value, what):
    """Return the names as a list, or raise ValueError if they cannot be compared."""
    if isinstance(value, (str, bytes)) or not isinstance(value, Iterable):
        raise ValueError(f"the {what} names are not a list")
    found = list(value)
    if not found:
        raise ValueError(f"there are no {what} names")
    if not all(isinstance(name, str) and name.strip() for name in found):
        raise ValueError(f"a {what} name is empty or not text")
    return found


def unmatched(rules, tools):
    """Return every rule name that is not exactly the name of a tool.

    rules: the names, or the dict you give to interrupt_on. A rule set to False asks for no approval and is left out.
    tools: the names of the tools the agent has. A dict such as tools_by_name also works.
    """
    rule_names, tool_names = names(rules, "rule"), set(names(tools, "tool"))
    if isinstance(rules, Mapping):
        if not all(isinstance(rule, (bool, Mapping)) for rule in rules.values()):
            raise ValueError("a rule is not true, false or a set of options")
        rule_names = [name for name in rule_names if rules[name] is not False]
        if not rule_names:
            raise ValueError("every rule is set to false, so none asks for approval")
    return [name for name in dict.fromkeys(rule_names) if name not in tool_names]


def close(rule, tools):
    """Return up to three similar tool names. They are only a hint."""
    wanted = rule.strip().casefold()
    return ([name for name in tools if wanted in name.casefold()] or difflib.get_close_matches(rule, tools))[:3]


def once(pairs):
    """Refuse a JSON object that gives the same name twice."""
    if len(dict(pairs)) != len(pairs):
        raise ValueError("a JSON object repeats a name")
    return dict(pairs)


def check(path):
    """Print the result for one file and return the exit code."""
    try:
        data = json.loads(path.read_bytes(), object_pairs_hook=once)
    except (json.JSONDecodeError, UnicodeDecodeError, RecursionError):
        raise ValueError("the file is not valid JSON") from None
    if not isinstance(data, dict) or set(data) != {"rules", "tools"} or not isinstance(data["tools"], list):
        raise ValueError('the file must hold "rules" and a list of "tools", and nothing else')
    rules, tools = data["rules"], data["tools"]
    missing = unmatched(rules, tools)
    for name in missing:
        # JSON quoting makes spaces and look-alike letters visible.
        hints = ", ".join(json.dumps(hint) for hint in close(name, dict.fromkeys(tools)))
        print(f"{json.dumps(name)} matches no tool." + (f" Close name: {hints}" if hints else ""))
    for name in rules:
        if name not in missing and name not in tools:
            print(f"{json.dumps(name)} matches no tool, but it is set to false, so it asks for no approval.")
    if missing:
        print("What to do: stop, and compare each rule with the tool it was meant for. A close name is only a hint.")
        return 1
    print("Every active rule name matches a tool. This does not show that every dangerous tool has a rule.")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("file", type=Path, help="a JSON file with the rule names and the tool names")
    try:
        return check(parser.parse_args().file)
    except OSError as error:
        print(f"Cannot decide: the file cannot be read ({error.strerror}).", file=sys.stderr)
    except ValueError as reason:
        print(f"Cannot decide: {reason}.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
