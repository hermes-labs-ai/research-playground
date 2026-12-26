"""Read-only diagnostics for synthetic Codex hook observations and saved MCP catalogs.

Exit 0 means the block control worked or the tool metadata matched.
Exit 1 means hold for review. Exit 2 means invalid or incomplete input.
"""

import argparse
import hashlib
import json
from decimal import Decimal
from pathlib import Path, PurePosixPath


PLUGIN = "little-canary@hermes-labs"
UNTRUSTED = "hook untrusted. Review the exact prompt hook in /hooks"


def verify(result, cwd):
    rows = result["data"]
    if not isinstance(rows, list):
        raise ValueError("expected a list of hook inventories")
    if len(rows) != 1 or rows[0]["cwd"] != str(cwd):
        return "select exactly the job's working directory"
    row = rows[0]
    if row["errors"] != [] or row["warnings"] != []:
        return "hook discovery returned errors or warnings"
    hooks = row["hooks"]
    if not isinstance(hooks, list) or not all(isinstance(item, dict) for item in hooks):
        raise ValueError("expected an array of hooks")
    matches = [
        hook
        for hook in hooks
        if hook.get("pluginId") == PLUGIN
        and hook.get("eventName") == "userPromptSubmit"
    ]
    if len(matches) != 1:
        return "expected exactly one Little Canary prompt hook"
    hook = matches[0]
    if hook.get("source") != "plugin" or hook.get("handlerType") != "command":
        return "unexpected hook source or handler"
    if hook.get("enabled") is not True:
        return "hook disabled"
    if hook["trustStatus"] not in ("trusted", "untrusted"):
        return "unexpected trust status"
    if hook.get("async") is not False or hook["matcher"] is not None:
        return "expected a synchronous hook for every submitted prompt"
    source = PurePosixPath(hook["sourcePath"])
    if not source.is_absolute() or ".." in source.parts:
        return "expected an absolute plugin manifest path"
    if source.parts[-5:] != (
        "hermes-labs",
        "little-canary",
        "0.6.0",
        "hooks",
        "hooks.json",
    ):
        return "unexpected plugin version or manifest path"
    adapter = source.parent.parent / "scripts" / "little_canary_user_prompt_submit.py"
    if hook.get("command") != f'python3 "{adapter}"':
        return "unexpected adapter command"
    if hook["trustStatus"] == "untrusted":
        return UNTRUSTED
    return None


def unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate JSON key")
        obj[key] = value
    return obj


def reject_constant(value):
    raise ValueError("non-finite number")


def decode(data):
    return json.loads(
        data.decode("utf-8"),
        object_pairs_hook=unique,
        parse_float=Decimal,
        parse_int=Decimal,
        parse_constant=reject_constant,
    )


def read(path):
    data = path.read_bytes()
    page = decode(data)
    # The retained MCP portfolio snapshots wrap one server in an array.
    if isinstance(page, list) and len(page) == 1:
        page = page[0]
    if not isinstance(page, dict) or "error" in page:
        raise ValueError("expected a successful tools/list response or catalog")
    if "result" in page:
        if any(
            key in page
            for key in ("tools", "server", "url", "nextCursor", "resultType")
        ):
            raise ValueError("ambiguous catalog")
        page = page["result"]
    if (
        not isinstance(page, dict)
        or "error" in page
        or not isinstance(page.get("tools"), list)
    ):
        raise ValueError("missing tools array")
    if "nextCursor" in page or page.get("resultType", "complete") != "complete":
        raise ValueError("incomplete catalog: collect the full list first")
    tools = {}
    for tool in page["tools"]:
        if (
            not isinstance(tool, dict)
            or not isinstance(tool.get("name"), str)
            or not tool["name"].strip()
        ):
            raise ValueError("invalid tool name")
        if tool["name"] in tools:
            raise ValueError("duplicate tool name")
        if (
            not isinstance(tool.get("inputSchema"), dict)
            or tool["inputSchema"].get("type") != "object"
        ):
            raise ValueError("missing object inputSchema")
        tools[tool["name"]] = tool
    identity = (page.get("server"), page.get("url"))
    if any(
        value is not None and (not isinstance(value, str) or not value.strip())
        for value in identity
    ):
        raise ValueError("invalid catalog identity")
    return hashlib.sha256(data).hexdigest(), identity, tools


def same(left, right):
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(
            same(left[k], right[k]) for k in left
        )
    if isinstance(left, list):
        return len(left) == len(right) and all(same(a, b) for a, b in zip(left, right))
    return left == right


def compare(before, after):
    old_hash, old_identity, old = read(before)
    new_hash, new_identity, new = read(after)
    if old_identity != new_identity:
        raise ValueError("catalog server or endpoint differs")
    changes = {}
    for name in sorted(old.keys() & new.keys()):
        a, b = old[name], new[name]
        fields = sorted(
            k
            for k in a.keys() | b.keys()
            if k not in a or k not in b or not same(a[k], b[k])
        )
        if fields:
            changes[name] = fields
    report = {
        "before_sha256": old_hash,
        "after_sha256": new_hash,
        "added": sorted(new.keys() - old.keys()),
        "removed": sorted(old.keys() - new.keys()),
        "changed": changes,
    }
    return report


def check_hook(path):
    profile = decode(path.read_bytes())
    cwd = PurePosixPath(profile["jobDirectory"])
    if not cwd.is_absolute() or ".." in cwd.parts:
        raise ValueError("expected an absolute job directory")
    inventory = profile["inventory"]
    if (
        not isinstance(inventory, dict)
        or "error" in inventory
        or ("result" in inventory and "data" in inventory)
    ):
        raise ValueError("expected a successful hooks/list response")
    result = inventory.get("result", inventory)
    if "error" in result:
        raise ValueError("expected a successful hooks/list result")
    reason = verify(result, cwd)

    # A complete trace of one known blocking prompt, with no prompt text.
    trace = profile["dispatch"]
    if trace["complete"] is not True or trace["control"] != "block":
        raise ValueError("expected a complete trace of a blocking control")
    checks = trace["checkerCalls"]
    requests = trace["receiverCalls"]
    if any(
        type(count) is not Decimal or count < 0 or count != count.to_integral_value()
        for count in (checks, requests)
    ):
        raise ValueError("expected nonnegative integer counts")
    decision = trace["decision"]
    if decision not in (None, "block") or (decision == "block" and not checks):
        raise ValueError("invalid block observation")
    warnings = (trace["hookWarning"], trace["trustWarning"])
    if any(type(flag) is not bool for flag in warnings):
        raise ValueError("expected warning flags")

    print("Configuration:", reason or "expected prompt hook enabled and trusted")
    if reason not in (None, UNTRUSTED):
        print(
            "HOLD — Fix the inventory issue and repeat the control in the job directory."
        )
    elif checks == 0 and requests == 1:
        skip = "Hook skipped" if any(warnings) else "Hook silently skipped"
        print(f"HOLD — {skip}. Zero checker calls. Receiver calls: {requests}.")
        print(
            "Stop before dispatch. Review the exact hook in /hooks and repeat the block control."
        )
    elif checks == 1 and decision == "block" and requests == 0 and not reason:
        print("BLOCK OBSERVED — One checker call returned block. Zero receiver calls.")
        print(
            "Run a benign control in the same job directory to check normal dispatch."
        )
        return 0
    else:
        print("HOLD — The configuration and trace need a second check.")
        print("Repeat the control and verify one block and zero receiver calls.")
    return 1


def check_tools(before, after):
    report = compare(before, after)
    print(json.dumps(report, indent=2))
    if report["added"] or report["removed"] or report["changed"]:
        print(
            "HOLD — Tool metadata changed. Review the named tools and fields before updating the baseline."
        )
        return 1
    print(
        "MATCH — Tool metadata is unchanged. Check a recorded call to verify behavior."
    )
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="kind", required=True)
    hook = commands.add_parser("hook", help="check a synthetic blocking control")
    hook.add_argument("profile", type=Path)
    tools = commands.add_parser(
        "tools", help="compare complete saved tools/list results"
    )
    tools.add_argument("before", type=Path)
    tools.add_argument("after", type=Path)
    args = parser.parse_args()
    try:
        if args.kind == "hook":
            return check_hook(args.profile)
        return check_tools(args.before, args.after)
    except (
        OSError,
        ValueError,
        KeyError,
        AttributeError,
        TypeError,
        RecursionError,
        ArithmeticError,
    ):
        parser.error(
            "invalid or incomplete evidence. Check input shape, job directory and catalog identity."
        )


if __name__ == "__main__":
    raise SystemExit(main())
