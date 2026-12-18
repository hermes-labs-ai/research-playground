# Did the second task actually take zero seconds?

A team comparing two workflow runs sees two runtime rows in each export. Both show half a second for preparation and zero seconds for reporting. Can it count the reporting task as timed in both runs?

| Input | Planned tasks | Recorded runtimes | Export at 8456231 | Sum of recorded runtimes |
| --- | --- | --- | --- | --- |
| Missing row | a, b | a = 0.5 s | a = 0.5 s, b = 0 s | 0.5 s |
| Explicit zero | a, b | a = 0.5 s, b = 0 s | a = 0.5 s, b = 0 s | 0.5 s |

Only the second input records a runtime for b. The first leaves its duration unknown. Both inputs and both outputs passed the WfCommons validator. The two exported JSON objects were equal. Even knowing the total time and the number of planned tasks cannot recover which input was used.

[Compare three WfCommons revisions](compatibility.md). At the merge commit the export leaves out the missing task's execution row. The summary still counts it. Why can the same two recorded times give means of 0.301 and 0.452 seconds?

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

## Does a correct export guarantee a correct count?

The WfCommons team [merged our change](https://github.com/wfcommons/WfCommons/pull/173)
into the experimental `optional_task_runtime` branch. At the
[merge commit](https://github.com/wfcommons/WfCommons/commit/daef6098ff56d2f46482f191122e4525daa8c1b0),
the two exports differ. Does the runtime summary also distinguish the two inputs?

Continue in the same shell after the earlier example. This switches only the
temporary source checkout. The commands use the pinned branch commit, so the
result describes that revision regardless of later changes to the API.

```sh
git -C "$work/src" fetch --depth=1 https://github.com/wfcommons/WfCommons.git daef6098ff56d2f46482f191122e4525daa8c1b0
git -C "$work/src" checkout -q --detach FETCH_HEAD
PYTHONPATH="$work/src" "$work/venv/bin/python" replay.py "$work/schema.json" "$work/branch-runs"
PYTHONPATH="$work/src" "$work/venv/bin/python" - "$work" <<'PY'
import sys
from pathlib import Path

from wfcommons import Instance, InstanceAnalyzer

root = Path(sys.argv[1])
for case in ("missing", "zero"):
    path = root / "branch-runs" / f"{case}-export.json"
    run = Instance(path, schema_file=root / "schema.json")
    analyzer = InstanceAnalyzer()
    analyzer.append_instance(run)
    times = analyzer.build_summary(["report"])["report"]["runtime"]["data"]
    print(case, run.workflow.tasks["b"].has_execution, times)
PY
```

| Reporting task | Execution row in export | `has_execution` after reload | Summary data |
| --- | --- | --- | --- |
| Missing | Absent | `False` | `[0]` |
| Explicit zero | Present | `True` | `[0]` |

The [runtime getter](https://github.com/wfcommons/WfCommons/blob/daef6098ff56d2f46482f191122e4525daa8c1b0/wfcommons/common/task.py#L123-L131)
returns zero for a missing record. The [analyser](https://github.com/wfcommons/WfCommons/blob/daef6098ff56d2f46482f191122e4525daa8c1b0/wfcommons/wfinstances/instance_analyzer.py#L108-L109)
reads that value for every matching task. For a coverage count, check the
execution rows by ID. Here the first export covers **one of two** planned
tasks and the second covers **both**. Filtering out zeros would discard the
second run’s recorded value.

At [07ba0f5](https://github.com/wfcommons/WfCommons/commit/07ba0f58825dd8c36886da0b14bf6f5dfaa434c4)
on the same experimental branch, a missing runtime reloads as `None`. The summary
returns `[]` for the missing report and `[0]` for the recorded zero.
[Run the three-revision comparison](compatibility.md#reproduce) to check the
counts and see which arithmetic needs to change.
