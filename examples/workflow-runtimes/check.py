"""Compare recorded task runtimes before and after a WfFormat 1.6 conversion."""

import argparse
import json
import math
from pathlib import Path


def runtimes(document):
    """Map task ID to seconds. None means the execution row was absent."""
    if document["schemaVersion"] != "1.6":
        raise ValueError("expected WfFormat 1.6")
    workflow = document["workflow"]
    tasks = workflow["specification"]["tasks"]
    result = {task["id"]: None for task in tasks}
    if not result or len(result) != len(tasks):
        raise ValueError("expected unique planned task IDs and at least one task")
    for row in workflow["execution"]["tasks"]:
        key = row["id"]
        if key not in result or result[key] is not None:
            raise ValueError(f"unknown or repeated execution ID: {key}")
        seconds = row["runtimeInSeconds"]
        if (
            type(seconds) not in (int, float)
            or not math.isfinite(seconds)
            or seconds < 0
        ):
            raise ValueError(f"invalid runtime for {key}")
        result[key] = seconds
    return result


def compare(source, export):
    before, after = runtimes(source), runtimes(export)
    if before.keys() != after.keys():
        raise ValueError("planned task IDs changed")
    return {
        "planned": len(before),
        "source_rows": sum(v is not None for v in before.values()),
        "export_rows": sum(v is not None for v in after.values()),
        "changes": [
            {"id": key, "before": before[key], "after": after[key]}
            for key in sorted(before)
            if before[key] != after[key]
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("export", type=Path)
    args = parser.parse_args()
    try:
        report = compare(
            *(
                json.loads(p.read_text(encoding="utf-8"))
                for p in (args.source, args.export)
            )
        )
    except (OSError, KeyError, ValueError, TypeError, OverflowError) as error:
        parser.error(str(error))
    print(json.dumps(report, indent=2, allow_nan=False))
    return int(bool(report["changes"]))


if __name__ == "__main__":
    raise SystemExit(main())
