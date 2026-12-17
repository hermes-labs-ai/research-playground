"""Offline check of one workflow with one expected destination record per slot."""

from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
import argparse
import json
import re

ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,47}")
STAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")


def require(x, message):
    if not x:
        raise ValueError(message)


def fields(x, names):
    require(
        type(x) is dict and set(x) == set(names.split()), "Unexpected or missing field"
    )


def identifier(x):
    require(type(x) is str and ID.fullmatch(x), "Use short pseudonymous IDs")
    return x


def date(x):
    require(type(x) is str and STAMP.fullmatch(x), "Expected YYYY-MM-DDTHH:MM:SSZ")
    try:
        return datetime.strptime(x, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        raise ValueError("Invalid calendar timestamp") from None


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "Repeated JSON field")
    return obj


def load(path):
    return json.loads(Path(path).read_text(encoding="utf8"), object_pairs_hook=unique)


def classify(rows, covered, deadline, cutoff, multiple):
    """Two distinct IDs already disprove exactly one, even with partial coverage."""
    if len(rows) > 1:
        return multiple
    if deadline > cutoff:
        return "pending"
    if not covered:
        return "unknown"
    return "one" if rows else "missing"


def partition(events, deadline):
    by_deadline, late = [], []
    for event in events:
        if date(event["at"]) <= deadline:
            by_deadline.append(event)
        else:
            late.append(event)
    return by_deadline, late


def reconcile(batch):
    fields(batch, "workflow as_of grace_minutes coverage slots attempts records")
    workflow = identifier(batch["workflow"])
    cutoff = date(batch["as_of"])
    grace = batch["grace_minutes"]
    require(type(grace) is int and 0 <= grace <= 10080, "Invalid deadline allowance")
    cov = batch["coverage"]
    fields(cov, "attempts records")
    end = {k: date(v) if v is not None else None for k, v in cov.items()}
    require(
        all(t is None or t <= cutoff for t in end.values()), "Coverage exceeds snapshot"
    )
    for k in ("slots", "attempts", "records"):
        require(type(batch[k]) is list, "Expected lists of rows")
    slots = {}
    for s in batch["slots"]:
        fields(s, "slot due")
        key = identifier(s["slot"])
        require(key not in slots, "Schedule key repeated")
        due = date(s["due"])
        require(due <= cutoff, "Future slot in snapshot")
        slots[key] = due
    require(slots, "Expected schedule cannot be empty")
    indexed = {k: defaultdict(list) for k in end}
    repetitions = {k: 0 for k in end}
    for kind in indexed:
        seen = {}
        for row in batch[kind]:
            fields(row, "id slot at status" if kind == "attempts" else "id slot at")
            if kind == "attempts":
                require(
                    row["status"] in ("complete", "failed", "timeout", "started"),
                    "Unknown attempt state",
                )
            rid, slot = identifier(row["id"]), identifier(row["slot"])
            t = date(row["at"])
            require(t <= cutoff, "Observation after snapshot")
            require(
                slot not in slots or t >= slots[slot],
                "Observation before scheduled time",
            )
            if rid in seen:
                require(seen[rid] == row, "Conflicting event ID in " + kind)
                repetitions[kind] += 1
                continue
            seen[rid] = row
            indexed[kind][slot].append(row)

    def ids(rs):
        return sorted(r["id"] for r in rs)

    rows = []
    for key, due in sorted(slots.items(), key=lambda item: (item[1], item[0])):
        deadline = due + timedelta(minutes=grace)
        attempts, late_attempts = partition(indexed["attempts"][key], deadline)
        records, late_records = partition(indexed["records"][key], deadline)
        covered = {k: t is not None and t >= deadline for k, t in end.items()}
        execution = classify(
            attempts, covered["attempts"], deadline, cutoff, "multiple"
        )
        result = classify(records, covered["records"], deadline, cutoff, "duplicate")
        rows.append(
            dict(
                slot=key,
                due=due.isoformat() + "Z",
                deadline=deadline.isoformat() + "Z",
                execution=execution,
                outcome=result,
                attempts=ids(attempts),
                records=ids(records),
                completed=ids([e for e in attempts if e["status"] == "complete"]),
                late_attempts=ids(late_attempts),
                late_records=ids(late_records),
                multiple_records_seen=len(indexed["records"][key]) > 1,
                coverage=covered,
            )
        )
    extras = sorted((set(indexed["attempts"]) | set(indexed["records"])) - set(slots))
    return dict(
        workflow=workflow,
        as_of=batch["as_of"],
        grace_minutes=grace,
        coverage=cov,
        rows=rows,
        collapsed=repetitions,
        unmatched=[
            dict(
                slot=s,
                attempts=ids(indexed["attempts"][s]),
                records=ids(indexed["records"][s]),
            )
            for s in extras
        ],
    )


def display(result):
    def show(ids):
        return ",".join(ids) or "-"

    lines = [
        "Slot / attempts by deadline / runner complete / records by deadline / outcome / late records"
    ]
    for row in result["rows"]:
        lines.append(
            " / ".join(
                [
                    row["slot"],
                    show(row["attempts"]),
                    show(row["completed"]),
                    show(row["records"]),
                    row["outcome"],
                    show(row["late_records"]),
                ]
            )
        )
    for row in result["unmatched"]:
        lines.append(
            f"Unmatched slot {row['slot']} / attempts {show(row['attempts'])} / records {show(row['records'])}"
        )
    collapsed = result["collapsed"]
    lines.append(
        f"Extra copies ignored / attempts {collapsed['attempts']} / records {collapsed['records']}"
    )
    return "\n".join(lines)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "input", type=Path, nargs="?", default=Path(__file__).with_name("example.json")
    )
    ap.add_argument(
        "--json",
        action="store_true",
        help="Include deadlines, coverage and late attempts",
    )
    args = ap.parse_args()
    try:
        result = reconcile(load(args.input))
    except (ValueError, OverflowError, RecursionError, OSError) as exc:
        ap.error(
            "No report produced. "
            + (str(exc) if type(exc) is ValueError else type(exc).__name__)
        )
    print(json.dumps(result, indent=2) if args.json else display(result))
