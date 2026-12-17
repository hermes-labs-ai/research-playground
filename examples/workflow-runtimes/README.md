# Did the second task actually take zero seconds?

A team comparing two workflow runs sees two runtime rows in each export. Both show half a second for preparation and zero seconds for reporting. Can it count the reporting task as timed in both runs?

| Input | Planned tasks | Recorded runtimes | After export | Sum of recorded runtimes |
| --- | --- | --- | --- | --- |
| Missing row | a, b | a = 0.5 s | a = 0.5 s, b = 0 s | 0.5 s |
| Explicit zero | a, b | a = 0.5 s, b = 0 s | a = 0.5 s, b = 0 s | 0.5 s |

Only the second input records a runtime for b. The first leaves its duration unknown. Both inputs and both outputs passed the WfCommons validator. The two exported JSON objects were equal. Even knowing the total time and the number of planned tasks cannot recover which input was used.

[Try the same question on published workflow records](published.md). All 44,230 planned tasks in the two selected application folders have runtime rows. Four runs contain explicit zeros. Remove one row from each copy and compare the two exports.

[Why does the same file give medians of 0 and 30 seconds?](medians.md) Compare all 318 unedited files or [download the two-file offline worksheet](medians.md#run-the-two-file-lesson-offline).

## Check a conversion

Keep the original execution rows alongside the export. Compare the same workflow before and after conversion with Python 3.10 or later. The checker reads two local WfFormat 1.6 JSON documents with execution sections and uses only the standard library.

```sh
python3 check.py original.json exported.json
```

An exit code of 0 means the runtime rows match by task ID. A 1 identifies a changed time, added row or lost row. A 2 means the inputs could not be compared. The checker requires unique IDs and identical planned ID sets. Validate the files separately. This comparison assumes stable IDs and units and says nothing about task success or timer precision.

## Reproduce the two examples

Run these commands from this directory with Git, curl and [uv](https://docs.astral.sh/uv/). The setup downloads the pinned source, schema and Python dependencies. The synthetic replay needs no workflow engine, credentials or model calls.

```sh
work=$(mktemp -d)
git init -q "$work/src"
git -C "$work/src" fetch --depth=1 https://github.com/wfcommons/WfCommons.git 8456231f1e33021b4c35f1d921ea631ec7dd094d
git -C "$work/src" checkout -q --detach FETCH_HEAD
curl -fsSL https://raw.githubusercontent.com/wfcommons/WfFormat/v1.6/wfcommons-schema.json -o "$work/schema.json"
uv venv --python 3.12 "$work/venv"
uv pip install --python "$work/venv/bin/python" -r "$work/src/pyproject.toml"
PYTHONPATH="$work/src" "$work/venv/bin/python" replay.py "$work/schema.json" "$work/runs"
python3 check.py "$work/runs/zero.json" "$work/runs/zero-export.json"
python3 check.py "$work/runs/missing.json" "$work/runs/missing-export.json"
```

The last command deliberately exits 1. Look for `{"id": "b", "before": null, "after": 0}`. Here `null` denotes an absent source row. Run `python3 -m unittest -q` for the checker tests.

## What explains the result?

At [WfCommons revision 8456231](https://github.com/wfcommons/WfCommons/tree/8456231f1e33021b4c35f1d921ea631ec7dd094d), the [instance reader](https://github.com/wfcommons/WfCommons/blob/8456231f1e33021b4c35f1d921ea631ec7dd094d/wfcommons/wfinstances/instance.py#L159-L169) supplies a zero runtime when the task has no execution record. The [writer](https://github.com/wfcommons/WfCommons/blob/8456231f1e33021b4c35f1d921ea631ec7dd094d/wfcommons/common/workflow.py#L223-L234) emits a row for every task. The example follows the partial execution pattern in the project's [minimal instance test](https://github.com/wfcommons/WfCommons/blob/8456231f1e33021b4c35f1d921ea631ec7dd094d/tests/unit/wfinstances/test_instances.py#L163-L184). The replay checks the digest of the [WfFormat 1.6 schema](https://github.com/wfcommons/WfFormat/blob/v1.6/wfcommons-schema.json).

This observation concerns a development revision and two synthetic inputs. It does not establish how often this occurs in published datasets. A zero in a standalone export is ambiguous. Preserve any explicit zeros and report runtime coverage from the original rows.
