"""Check planned ownership of one workflow across two schedulers, offline."""

import argparse
from collections import defaultdict
import json
from pathlib import Path

from reconcile import date, fields, identifier, load, require


def check(plan):
    fields(plan, "workflow expected old new")
    workflow = identifier(plan["workflow"])
    by_time = defaultdict(lambda: {"expected": [], "old": [], "new": []})
    for source in ("expected", "old", "new"):
        slots = plan[source]
        require(type(slots) is list, "Expected a list for " + source)
        seen = set()
        for row in slots:
            fields(row, "slot due")
            key = identifier(row["slot"])
            require(key not in seen, "Repeated slot ID in " + source)
            seen.add(key)
            due = row["due"]
            date(due)  # Strict UTC to the second, sortable as supplied.
            by_time[due][source].append(key)

    require(plan["expected"], "Expected schedule cannot be empty")
    rows = []
    for due, slots in sorted(by_time.items()):
        require(len(slots["expected"]) <= 1, "Ambiguous expected time")
        count = len(slots["old"]) + len(slots["new"])
        if not slots["expected"]:
            status = "extra"
        elif count == 0:
            status = "gap"
        elif count > 1:
            status = "overlap"
        else:
            status = "covered"
        rows.append(
            dict(
                due=due,
                expected=next(iter(slots["expected"]), None),
                old=sorted(slots["old"]),
                new=sorted(slots["new"]),
                status=status,
            )
        )
    return dict(
        workflow=workflow,
        expected=len(plan["expected"]),
        assignments=len(plan["old"]) + len(plan["new"]),
        exceptions=sum(row["status"] != "covered" for row in rows),
        rows=rows,
    )


def display(report):
    lines = [
        f"{report['workflow']} / {report['expected']} expected / "
        f"{report['assignments']} assignments / {report['exceptions']} exceptions",
        "Due UTC / Expected / Old / New / Status",
    ]
    for row in report["rows"]:
        lines.append(
            " / ".join(
                [
                    row["due"],
                    row["expected"] or "-",
                    ",".join(row["old"]) or "-",
                    ",".join(row["new"]) or "-",
                    row["status"],
                ]
            )
        )
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "input", type=Path, nargs="?", default=Path(__file__).with_name("cutover.json")
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        report = check(load(args.input))
    except (ValueError, OSError, RecursionError) as exc:
        parser.error(
            "No report produced. "
            + (str(exc) if type(exc) is ValueError else type(exc).__name__)
        )
    print(json.dumps(report, indent=2) if args.json else display(report))
    raise SystemExit(1 if report["exceptions"] else 0)
