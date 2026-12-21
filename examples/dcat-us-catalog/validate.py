"""Check local catalog JSON against GSA's DCAT-US 3.0 definitions."""

import argparse
import json
import sys
from pathlib import Path

try:
    from jsonschema import Draft202012Validator
    from jsonschema.exceptions import SchemaError
    from referencing import Registry, Resource
    from referencing.exceptions import CannotDetermineSpecification, Unresolvable
except ImportError as error:
    print(f"Could not load validator dependencies: {error}", file=sys.stderr)
    sys.exit(2)


CATALOG_ID = "https://resources.data.gov/dcat-us/3.0.0/definitions/catalog"


def reject_non_json_number(value):
    raise ValueError(f"{value} is not a JSON number")


def read_json(path):
    with path.open(encoding="utf-8-sig") as source:
        return json.load(source, parse_constant=reject_non_json_number)


def load_definitions(directory):
    resources = {}
    for path in sorted(directory.glob("*.json")):
        schema = read_json(path)
        schema_id = schema.get("$id") if isinstance(schema, dict) else None
        if not isinstance(schema_id, str) or not schema_id.strip():
            raise ValueError(f"{path.name} needs a nonempty string $id")
        if schema_id in resources:
            raise ValueError(f"{path.name} repeats the schema ID {schema_id}")
        Draft202012Validator.check_schema(schema)
        resources[schema_id] = Resource.from_contents(schema)
    return Registry().with_resources(resources.items())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("definitions", type=Path, help="GSA jsonschema/definitions directory")
    parser.add_argument("catalog", type=Path, help="local catalog JSON file")
    args = parser.parse_args()

    format_checker = Draft202012Validator.FORMAT_CHECKER
    if not {"date", "date-time", "iri"}.issubset(format_checker.checkers):
        parser.error("install jsonschema[format] to check DCAT-US formats")

    try:
        registry = load_definitions(args.definitions)
        validator = Draft202012Validator(
            {"$ref": CATALOG_ID}, registry=registry, format_checker=format_checker
        )
        errors = sorted(
            validator.iter_errors(read_json(args.catalog)),
            key=lambda error: (error.json_path, error.message),
        )
    except (OSError, ValueError, SchemaError, CannotDetermineSpecification, Unresolvable) as error:
        print(f"Could not validate using local definitions: {error}", file=sys.stderr)
        return 2

    if errors:
        for error in errors:
            print(f"{error.json_path}: {error.message}", file=sys.stderr)
        return 1

    print("Catalog passes DCAT-US 3.0 JSON Schema validation.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
