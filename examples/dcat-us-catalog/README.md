# Validate a DCAT-US 3.0 catalog offline

The DCAT-US `Catalog.json` schema refers to separate Dataset and Distribution schemas. A local copy of the catalog schema alone leaves those references unresolved. The [validator](validate.py) loads the complete definitions directory and registers each schema by its `$id`. It reports where an invalid catalog failed.

## Set up and run

Use Python 3.13 or later, Git and uv. From the root of a Research Playground checkout, run:

```sh
scratch="$(mktemp -d)"
git init --quiet "$scratch/dcat-us"
git -C "$scratch/dcat-us" fetch --quiet --depth 1 \
  https://github.com/GSA/dcat-us.git 4996591483b52f4ccc0cb72c42e4ec3fe59a4b06
git -C "$scratch/dcat-us" checkout --quiet --detach FETCH_HEAD
uv venv "$scratch/venv"
uv pip install --python "$scratch/venv/bin/python" \
  'jsonschema[format]==4.26.0' 'referencing==0.37.0'
defs="$scratch/dcat-us/jsonschema/definitions"
"$scratch/venv/bin/python" examples/dcat-us-catalog/replay.py "$defs" "$scratch"
```

The setup fetches the pinned schemas and Python dependencies. The replay and subsequent validation run offline. Expect eight PASS lines, including the deliberately incomplete-schema and invalid-catalog cases.

To validate your own catalog, use the same checkout and environment:

```sh
"$scratch/venv/bin/python" examples/dcat-us-catalog/validate.py "$defs" /path/to/data.json
```

| Exit code | Meaning |
| --- | --- |
| 0 | The catalog passed JSON Schema validation. |
| 1 | The catalog violated the schema. The diagnostic names the JSON path. |
| 2 | The check could not run. Inspect the input file, dependency installation or definitions directory. |

## What the replay establishes

The same catalog passes with the complete registry and fails to resolve Dataset when the registry contains only `Catalog.json`. Removing a nested dataset title or making its distribution URL invalid produces an error at that part of the catalog. Truncated JSON fails before schema validation.

All eight synthetic cases and all eight [GSA Catalog fixtures](https://github.com/GSA/dcat-us/tree/4996591483b52f4ccc0cb72c42e4ec3fe59a4b06/jsonschema/examples/Catalog) returned the expected results with network access disabled during validation. The script checks the JSON representation against the pinned definitions and format checks. Publication requirements and whether a URL resolves are separate checks.

Read the [DCAT-US 3.0 reference](https://resources.data.gov/resources/dcat-us3/) and the [original command-line validation question](https://github.com/GSA/dcat-us/issues/182).
