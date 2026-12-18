"""Count recorded zeros in archived metadata and optionally replay one omission per file."""

import argparse
import csv
import hashlib
import json
from math import fsum
from pathlib import Path
from tempfile import TemporaryDirectory

from check import compare, runtimes


def count(document):
    values = runtimes(document).values()
    return len(values), sum(v is not None for v in values), sum(v == 0 for v in values)


def omit_row(document, key):
    """Keep the plan intact and adjust the declared total if removing a nonzero time."""
    workflow = document["workflow"]
    execution = workflow["execution"]
    rows = [row for row in execution["tasks"] if row["id"] != key]
    if len(rows) != len(execution["tasks"]) - 1:
        raise ValueError(f"expected exactly one execution for {key}")
    edited = {**execution, "tasks": rows}
    metrics = execution.get("metrics", {})
    total = "sumTaskRuntimesInSeconds"
    if total in metrics and runtimes(document)[key] != 0:
        edited["metrics"] = {**metrics, total: fsum(row["runtimeInSeconds"] for row in rows)}
    return {**document, "workflow": {**workflow, "execution": edited}}


def omit_one_zero(document):
    """Drop just the first recorded zero in file order from a private copy."""
    for row in document["workflow"]["execution"]["tasks"]:
        if row["runtimeInSeconds"] == 0:
            return row["id"], omit_row(document, row["id"])
    raise ValueError("no recorded zero")


def round_trip(document, schema):
    """Load and re-read the generated JSON. Instance validates both files."""
    from wfcommons.wfinstances import Instance

    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "input.json"
        path.write_text(json.dumps(document), encoding="utf-8")
        workflow = Instance(path, schema).workflow
        workflow.generate_json()
        export = Path(tmp) / "export.json"
        export.write_text(json.dumps(workflow.workflow_json), encoding="utf-8")
        return Instance(export, schema)


def verified_records(root):
    with Path(__file__).with_name("records.csv").open(encoding="utf-8") as stream:
        records = list(csv.DictReader(stream))
    if len(records) != 28 or len({r["path"] for r in records}) != 28:
        raise ValueError("expected 28 different paths")
    for record in records:
        path = root / record["path"]
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != record["sha256"]:
            raise ValueError(f"input differs from the pinned file: {path}")
        doc = json.loads(raw)
        counts = count(doc)
        if counts != tuple(int(record[k]) for k in ("planned", "recorded", "zeros")):
            raise ValueError(f"unexpected counts in {path}")
        yield path, doc, counts


def run(root, schema):
    if schema:
        from replay import verify_schema

        verify_schema(schema)

    totals = [0, 0, 0]
    for path, doc, counts in verified_records(root):
        totals = [x + y for x, y in zip(totals, counts)]
        if schema and counts[2]:
            omitted, edited = omit_one_zero(doc)
            for label, data in (("original", doc), (omitted, edited)):
                result = compare(data, round_trip(data, schema).instance)
                print(path.name, label, json.dumps(result))
    print("planned, recorded, zero:", *totals)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instances", type=Path, help="local WfInstances root")
    parser.add_argument("--schema", type=Path, help="also run the WfCommons comparison")
    args = parser.parse_args()
    run(args.instances, args.schema)
