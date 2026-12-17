"""Validate the recorded experiment with the Python standard library."""

import json
from pathlib import Path
import sys


def check(report):
    if report["versions"] != {
        "agno": "3.3.4",
        "little-canary": "0.5.2",
        "openai": "3.72.0",
        "httpx": "0.29.0",
    }:
        raise ValueError("The library versions differ from the recorded experiment.")
    remaining = {
        (mode, size, enabled)
        for mode in ("sync", "async")
        for size, enabled in ((42, True), (20000, True), (20001, True), (20001, False))
    }
    for row in report["cases"]:
        key = (row["mode"], row["characters"], row["hook"])
        if (
            type(row["hook"]) is not bool
            or type(row["characters"]) is not int
            or key not in remaining
        ):
            raise ValueError(f"Duplicate or unexpected condition {key}")
        remaining.remove(key)
        if any(
            type(row[k]) is not int for k in ("tool_runs", "requests", "output_chars")
        ):
            raise ValueError("Expected integer counts.")
        if (row["tool_runs"], row["requests"]) != (1, 2):
            raise ValueError(f"Expected one lookup and two requests for {key}")
        withheld = row["hook"] and row["characters"] == 20001
        result = "notice only" if withheld else "original text"
        length = 159 if withheld else row["characters"]
        if (
            row["ticket_marker"] is not (not withheld)
            or row["next_request"] != result
            or row["output_chars"] != length
        ):
            raise ValueError(f"Unexpected tool output in the second request for {key}")
    if remaining:
        raise ValueError(f"Missing conditions {sorted(remaining)}")


if __name__ == "__main__":
    source = (
        Path(sys.argv[1])
        if len(sys.argv) > 1
        else Path(__file__).with_name("recorded.json")
    )
    check(json.loads(source.read_text(encoding="utf-8")))
    print(
        "8 lookups ran. 6 returned the ticket to the next request. 2 returned only a notice."
    )
    print(
        "At 20,001 characters, removing the hook restored the full ticket in both modes."
    )
