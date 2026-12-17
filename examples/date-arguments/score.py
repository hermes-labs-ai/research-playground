"""Score tool selection and complete calls from a saved trial."""

import json
import sys
from collections import defaultdict
from pathlib import Path

from trial import CASES, requests


def assess(message, target, date):
    """Return two booleans: exact single name, then exact name and inputs."""
    calls = message.get("tool_calls") or []
    if not isinstance(calls, list) or len(calls) != 1 or not isinstance(calls[0], dict):
        return False, False
    function = calls[0].get("function")
    if not isinstance(function, dict) or function.get("name") != target:
        return False, False
    return True, function.get("arguments") == {"date": date}


def replay(path):
    with path.open() as source:
        for line, (meta, _) in zip(source, requests(), strict=True):
            row = json.loads(line)
            if any(row.get(k) != v for k, v in meta.items()):
                raise ValueError(f"Request mismatch at {meta}")
            target, _, _, date = CASES[row["case"]]
            name, exact = assess(row["message"], target, date)
            yield dict(row, name=name, exact=exact)


if __name__ == "__main__":
    groups = defaultdict(list)
    for row in replay(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("calls.jsonl")):
        groups[row["model"], row["wording"], row["example"]].append(row)
    print("model wording example calls name exact")
    for key, rows in groups.items():
        print(
            *key, len(rows), sum(r["name"] for r in rows), sum(r["exact"] for r in rows)
        )
