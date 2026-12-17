"""Count recorded zeros in archived metadata and optionally replay one omission per file."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from check import compare, runtimes


def count(document):
    values = runtimes(document).values()
    return len(values), sum(v is not None for v in values), sum(v == 0 for v in values)


def omit_one_zero(document):
    """Drop just the first recorded zero in file order from a private copy."""
    workflow = document["workflow"]
    execution = workflow["execution"]
    rows = execution["tasks"].copy()
    for index, row in enumerate(rows):
        if row["runtimeInSeconds"] == 0:
            rows.pop(index)
            edited = {**execution, "tasks": rows}
            return row["id"], {**document, "workflow": {**workflow, "execution": edited}}
    raise ValueError("no recorded zero")


def replay(document, schema, validator):
    from wfcommons.wfinstances import Instance

    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "input.json"
        path.write_text(json.dumps(document), encoding="utf-8")
        workflow = Instance(path, schema).workflow
        workflow.generate_json()
        exported = workflow.workflow_json
        validator.validate_instance(exported)
        return compare(document, exported)


def run(root, schema):
    if schema:
        from replay import SCHEMA_SHA256
        from wfcommons.wfinstances import SchemaValidator

        if hashlib.sha256(schema.read_bytes()).hexdigest() != SCHEMA_SHA256:
            raise ValueError("expected the pinned WfFormat 1.6 schema")
        validator = SchemaValidator(schema)

    totals = [0, 0, 0]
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
        totals = [x + y for x, y in zip(totals, counts)]
        if schema and counts[2]:
            omitted, edited = omit_one_zero(doc)
            for label, data in (("original", doc), (omitted, edited)):
                result = replay(data, schema, validator)
                print(path.name, label, json.dumps(result))
    print("planned, recorded, zero:", *totals)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instances", type=Path, help="local WfInstances root")
    parser.add_argument("--schema", type=Path, help="also run the WfCommons comparison")
    args = parser.parse_args()
    run(args.instances, args.schema)
