"""Replay the offline catalog CLI with a synthetic one-dataset catalog."""

import argparse
from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


VALIDATOR = Path(__file__).with_name("validate.py").resolve()
CATALOG = {
    "dataset": [
        {
            "identifier": "sample-library-hours",
            "title": "Library hours",
            "description": "Synthetic data for a library schedule.",
            "contactPoint": {
                "fn": "Example data team",
                "hasEmail": "mailto:data@example.org",
            },
            "distribution": [{"downloadURL": "https://example.org/données.csv"}],
        }
    ]
}


def check(label, definitions, catalog, expected_status, expected_text):
    result = subprocess.run(
        [sys.executable, "-B", str(VALIDATOR), str(definitions), str(catalog)],
        capture_output=True,
        text=True,
        timeout=10,
    )
    output = result.stdout if expected_status == 0 else result.stderr
    if result.returncode != expected_status or expected_text not in output:
        raise SystemExit(
            f"{label}: expected exit {expected_status} with {expected_text!r}, "
            f"got {result.returncode}\n{result.stdout}{result.stderr}"
        )
    print(f"PASS {label} (exit {result.returncode})")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("definitions", type=Path)
    parser.add_argument("scratch", type=Path, help="existing directory for disposable fixtures")
    args = parser.parse_args()

    with TemporaryDirectory(prefix="catalog fixtures ", dir=args.scratch) as directory:
        fixtures = Path(directory)
        catalog_file = fixtures / "library catalog.json"
        catalog_file.write_text(json.dumps(CATALOG, ensure_ascii=False), encoding="utf-8-sig")
        check("valid catalog with UTF-8 BOM and IRI", args.definitions, catalog_file, 0, "passes")

        partial_defs = fixtures / "partial definitions"
        partial_defs.mkdir()
        shutil.copyfile(args.definitions / "Catalog.json", partial_defs / "Catalog.json")
        check("catalog definition alone", partial_defs, catalog_file, 2, "definitions/dataset")

        data = deepcopy(CATALOG)
        del data["dataset"][0]["title"]
        catalog_file.write_text(json.dumps(data), encoding="utf-8")
        check("missing nested title", args.definitions, catalog_file, 1, "$.dataset[0]: 'title'")

        data = deepcopy(CATALOG)
        data["dataset"][0]["distribution"][0]["downloadURL"] = "not an IRI"
        catalog_file.write_text(json.dumps(data), encoding="utf-8")
        check(
            "invalid nested IRI",
            args.definitions,
            catalog_file,
            1,
            "$.dataset[0].distribution[0].downloadURL",
        )

        catalog_file.write_text('{"dataset":', encoding="utf-8")
        check("invalid JSON", args.definitions, catalog_file, 2, "Expecting value")

        catalog_file.write_text('{"dataset":[],"x-test":NaN}', encoding="utf-8")
        check("non-JSON number", args.definitions, catalog_file, 2, "NaN is not a JSON number")

        catalog_file.write_text(json.dumps(CATALOG), encoding="utf-8")
        invalid_defs = fixtures / "invalid definitions"
        invalid_defs.mkdir()
        (invalid_defs / "Catalog.json").write_text("[]", encoding="utf-8")
        check("definition is not a schema object", invalid_defs, catalog_file, 2, "string $id")

        shutil.copyfile(args.definitions / "Catalog.json", invalid_defs / "Catalog.json")
        shutil.copyfile(args.definitions / "Catalog.json", invalid_defs / "Duplicate.json")
        check("repeated schema ID", invalid_defs, catalog_file, 2, "repeats the schema ID")


if __name__ == "__main__":
    main()
