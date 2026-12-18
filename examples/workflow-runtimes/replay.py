"""Generate two inputs, round-trip each in WfCommons and compare their runtime rows."""

import argparse
import hashlib
import json
from pathlib import Path

from wfcommons.wfinstances import Instance, SchemaValidator

from check import compare

SCHEMA_SHA256 = "d2b86aaf3b8d97d46c1e5cb7ca6237f4801e9cfe67098833a9c03fb3e9c52f14"


def sample(explicit_zero):
    rows = [{"id": "a", "runtimeInSeconds": 0.5}]
    if explicit_zero:
        rows.append({"id": "b", "runtimeInSeconds": 0})
    return {
        "name": "report",
        "schemaVersion": "1.6",
        "workflow": {
            "specification": {
                "tasks": [
                    {"id": "a", "name": "prepare", "parents": [], "children": ["b"]},
                    {"id": "b", "name": "report", "parents": ["a"], "children": []},
                ]
            },
            "execution": {
                "makespanInSeconds": 1,
                "executedAt": "2026-11-01T00:00:00Z",
                "tasks": rows,
            },
        },
    }


def verify_schema(schema):
    if hashlib.sha256(schema.read_bytes()).hexdigest() != SCHEMA_SHA256:
        raise ValueError("expected the pinned WfFormat 1.6 schema")


def replay(schema, dest):
    verify_schema(schema)
    validator = SchemaValidator(schema)
    dest.mkdir()
    outputs = []
    for name in ("missing", "zero"):
        original = sample(name == "zero")
        validator.validate_instance(original)
        source = dest / f"{name}.json"
        source.write_text(json.dumps(original, indent=2), encoding="utf-8")
        workflow = Instance(source, schema_file=schema).workflow
        workflow.generate_json()
        export = workflow.workflow_json
        validator.validate_instance(export)
        (dest / f"{name}-export.json").write_text(
            json.dumps(export, indent=2), encoding="utf-8"
        )
        print(name, json.dumps(compare(original, export)))
        outputs.append(export)
    print("Equal exported objects:", outputs[0] == outputs[1])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("schema", type=Path)
    parser.add_argument("new_directory", type=Path)
    args = parser.parse_args()
    replay(args.schema, args.new_directory)
