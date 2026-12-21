"""Check local catalog JSON against GSA's DCAT-US 3.0 definitions."""

import argparse
import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from referencing.exceptions import CannotDetermineSpecification, Unresolvable


CATALOG_ID = "https://resources.data.gov/dcat-us/3.0.0/definitions/catalog"


def read_json(path):
    with path.open(encoding="utf-8-sig") as source:
        return json.load(source)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("definitions", type=Path, help="GSA jsonschema/definitions directory")
    parser.add_argument("catalog", type=Path, help="local catalog JSON file")
    args = parser.parse_args()

    format_checker = Draft202012Validator.FORMAT_CHECKER
    if not {"date", "date-time", "iri"}.issubset(format_checker.checkers):
        parser.error("install jsonschema[format] to check DCAT-US formats")

    try:
        registry = Registry().with_resources(
            (schema["$id"], Resource.from_contents(schema))
            for schema in (
                read_json(path) for path in sorted(args.definitions.glob("*.json"))
            )
        )
        validator = Draft202012Validator(
            {"$ref": CATALOG_ID}, registry=registry, format_checker=format_checker
        )
        errors = sorted(
            validator.iter_errors(read_json(args.catalog)),
            key=lambda error: (error.json_path, error.message),
        )
    except (OSError, ValueError, KeyError, CannotDetermineSpecification, Unresolvable) as error:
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
