"""Verify one direct MCP call in Claude Code stream-json. No network or raw output."""
import json
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

class Mismatch(ValueError):
    pass

def require(ok, reason):
    if not ok:
        raise Mismatch(reason)

def unique(pairs):
    data = {}
    for k, v in pairs:
        require(k not in data, "duplicate JSON key")
        data[k] = v
    return data

def decode(text):
    return json.loads(text, parse_float=Decimal, object_pairs_hook=unique, parse_constant=lambda _: require(False, "invalid number"))

def equal(a, b):
    # Keep booleans distinct from numbers, including inside nested objects.
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(equal(v, b[k]) for k, v in a.items())
    if isinstance(a, list):
        return len(a) == len(b) and all(equal(x, y) for x, y in zip(a, b))
    return a == b

def extract(content):
    if isinstance(content, list):
        require(len(content) == 1 and content[0].get("type") == "text", "ambiguous tool result")
        content = content[0]["text"]
    require(isinstance(content, str), "expected JSON text")
    obj = decode(content)
    require(isinstance(obj, dict), "expected result fields")
    return obj

def check(lines, profile):
    server, tool = profile["server"], profile["tool"]
    require(all(isinstance(x, str) and x.strip() for x in (server, tool, profile["answer"])), "empty profile")
    require(isinstance(profile["arguments"], dict) and isinstance(profile["fields"], dict)
            and profile["fields"], "incomplete profile")
    wanted = "mcp__" + server + "__" + tool
    connected = called = returned = complete = False
    seen, pending = set(), set()
    target = None
    session = None
    for line in lines:
        if not line.strip():
            continue
        event = decode(line)
        require(not complete, "data after final answer")
        kind = event["type"]
        if "session_id" in event:
            current = event["session_id"]
            require(isinstance(current, str) and current.strip(), "missing session")
            require(session is None or current == session, "unexpected session")
            session = current
        if kind == "system" and event.get("subtype") == "init":
            require(not connected, "multiple initializations")
            states = [s.get("status") for s in event["mcp_servers"] if s["name"] == server]
            require(states == ["connected"], "connection unconfirmed")
            require("session_id" in event, "missing session")
            connected = True
        if kind == "stream_event":
            raise Mismatch("use complete messages without partial events")
        if kind not in ("assistant", "user", "result"):
            continue
        require(connected and event.get("session_id") == session, "unexpected session")
        require(event.get("parent_tool_use_id") is None, "nested turn outside test")
        if kind == "result":
            require(called and returned and not pending, "no matched call and return")
            require(event.get("subtype") == "success" and event.get("is_error") is False,
                    "client reported failure")
            require(event["result"] == profile["answer"], "answer differs")
            complete = True
            continue
        blocks = event["message"]["content"]
        require(isinstance(blocks, list), "expected content blocks")
        for b in blocks:
            if b["type"] == "tool_use":
                ident = b["id"]
                require(kind == "assistant" and isinstance(ident, str) and ident.strip()
                        and ident not in seen, "duplicate or invalid call ID")
                seen.add(ident)
                pending.add(ident)
                if b["name"] == "ToolSearch":
                    continue
                require(not called and b["name"] == wanted, "extra or unexpected tool call")
                require(equal(b["input"], profile["arguments"]), "arguments differ")
                called, target = True, ident
            elif b["type"] == "tool_result":
                ident = b["tool_use_id"]
                require(kind == "user" and ident in pending, "unmatched return")
                pending.remove(ident)
                if ident != target:
                    continue
                require(called and not returned, "duplicate return")
                require(b.get("is_error", False) is False, "tool reported failure")
                obj = extract(b["content"])
                for key, value in profile["fields"].items():
                    require(key in obj and equal(obj[key], value), "result differs")
                returned = True
    require(complete, "incomplete run")
    return "PASS"

def verdict(lines, profile):
    try:
        return check(lines, profile)
    except Mismatch as e:
        return "STOP · " + str(e)
    except (InvalidOperation, ValueError, AttributeError, KeyError, TypeError, RecursionError, OSError):
        return "STOP · invalid input"

if __name__ == "__main__":
    try:
        profile = decode(Path(sys.argv[1]).read_text(encoding="utf-8"))
        answer = verdict(sys.stdin, profile)
    except (InvalidOperation, ValueError, RecursionError, OSError, IndexError):
        answer = "STOP · provide a readable JSON profile"
    print(answer)
    sys.exit(0 if answer == "PASS" else 1)
