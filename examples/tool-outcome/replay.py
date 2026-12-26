"""Score one synthetic agent trace two ways. Run: python3 replay.py

    python3 replay.py --change tool     # call 2 picks a different tool
    python3 replay.py --change outcome  # call 1 returns a result

Each change edits one field of one call in memory. trace.json stays as it is.
Nothing here calls a model or a network service.
"""

import argparse
import json
from pathlib import Path

TRACE = Path(__file__).with_name("trace.json")

CHANGES = {
    "tool": (1, "selected", "get_news",
             "Change: call 2 now picks get_news. Its outcome stays the same."),
    "outcome": (0, "outcome", "ok",
                "Change: call 1 now returns a result. It still picks get_quote."),
}


def load():
    trace = json.loads(TRACE.read_text(encoding="utf-8"))
    return trace["task"], trace["calls"]


def apply(calls, change):
    index, field, value, _ = CHANGES[change]
    changed = [dict(call) for call in calls]
    changed[index][field] = value
    return changed


def score(calls):
    """Return (right tool picked, call returned a result, number of calls)."""
    picked = sum(call["selected"] == call["needed"] for call in calls)
    returned = sum(call["outcome"] == "ok" for call in calls)
    return picked, returned, len(calls)


def ratio(count, total):
    return f"{count}/{total} = {round(count / total, 2) if total else 0.0}"


def compare(new, old, total):
    if new == old:
        return "  (unchanged)"
    return f"  (was {ratio(old, total)})"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--change", choices=sorted(CHANGES))
    args = parser.parse_args(argv)

    task, original = load()
    calls = apply(original, args.change) if args.change else original

    print(f"Task: {task}")
    print("Synthetic trace. No model or network call runs.")
    if args.change:
        print(CHANGES[args.change][3])
    print()
    print(f"{'call':<6}{'needed tool':<19}{'selected tool':<19}outcome")
    for call in calls:
        print(f"{call['call']:<6}{call['needed']:<19}{call['selected']:<19}{call['outcome']}")
    print()

    picked, returned, total = score(calls)
    old_picked, old_returned, _ = score(original)
    note_picked = compare(picked, old_picked, total) if args.change else ""
    note_returned = compare(returned, old_returned, total) if args.change else ""
    print(f"Right tool picked:       {ratio(picked, total)}{note_picked}")
    print(f"Call returned a result:  {ratio(returned, total)}{note_returned}")


if __name__ == "__main__":
    main()
