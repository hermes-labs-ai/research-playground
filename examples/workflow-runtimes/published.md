# Should we discard zero-second rows?

A researcher sees zeros in a runtime table and considers dropping them as placeholders. What information would that destroy?

The [WfInstances collection](https://github.com/wfcommons/WfInstances/tree/2ad063fa93db9e6803c34b5644ca91d175d061a4/pegasus) provides a useful control. We compared planned task IDs with execution IDs in all 28 JSON files under Montage and Seismology at that revision. [File hashes and counts](records.csv) identify the inputs.

| Pegasus application | Files | Planned tasks | Recorded times | Missing rows | Explicit zeros |
| --- | ---: | ---: | ---: | ---: | ---: |
| Montage | 17 | 37,619 | 37,619 | 0 | 1,555 |
| Seismology | 11 | 6,611 | 6,611 | 0 | 0 |

Dropping all zero values would remove 1,555 recorded times from four Montage runs. A zero establishes what was recorded. It cannot tell us whether the task finished instantly or the measurement rounded down.

## Can a reader tell which row we removed?

We kept the original files intact. For each file containing a zero, we also made a local copy with the first zero-valued execution row removed in file order. The corresponding task stayed in the plan. The following counts are for **the edited copies only**.

| Montage file suffix | Rows before export | [WfCommons 8456231](https://github.com/wfcommons/WfCommons/tree/8456231f1e33021b4c35f1d921ea631ec7dd094d) | [Patch bdff0d1](https://github.com/wfcommons/WfCommons/pull/173) |
| --- | ---: | ---: | ---: |
| 02d-001 | 618 | 619 | 618 |
| 10d-001 | 4,845 | 4,846 | 4,845 |
| 15d-001 | 7,116 | 7,117 | 7,116 |
| 20d-001 | 9,804 | 9,805 | 9,804 |

On the unchanged originals, both revisions preserved every runtime by task ID. On the edited copies, 8456231 added exactly the omitted ID with a zero runtime each time. Patch bdff0d1 preserved each omission. All 16 input and export pairs passed the WfCommons validator with the pinned 1.6 schema.

The WfCommons team merged bdff0d1 into the experimental branch `optional_task_runtime`. The [merge commit](https://github.com/wfcommons/WfCommons/commit/daef6098ff56d2f46482f191122e4525daa8c1b0) has the same source tree as the tested patch. [Check what the runtime summary reports](README.md#does-a-correct-export-guarantee-a-correct-count) on two small inputs.

**Try it.** Find `mImgtbl_ID0000204` in the [619-task original](https://github.com/wfcommons/WfInstances/blob/2ad063fa93db9e6803c34b5644ca91d175d061a4/pegasus/montage/montage-chameleon-2mass-02d-001.json). Can the sum of runtimes tell you whether that row survived? Check the same ID in the first two reports below.

Only the controlled edits introduced missing rows. These results cannot estimate how often partial executions occur elsewhere. We compared task IDs and numeric runtimes, not complete file contents, workflow outcomes or the accuracy of the timers.

[Does the omission change the mean?](compatibility.md) Follow these four copies through `InstanceAnalyzer`. Then remove a 0.620-second row from a fresh copy of the 619-task run and compare the returned samples across three WfCommons revisions.

[Why does the same file give medians of 0 and 30 seconds?](medians.md) Compare all 318 unedited files and see when a filter changes the answer.

## Reproduce

From this directory, fetch just the two application folders with Git. Allow about 85 MB for the JSON files. Counting requires only Python 3.10 or later. No workflow runs.

```sh
data=$(mktemp -d)
git -C "$data" init -q
git -C "$data" sparse-checkout set pegasus/montage pegasus/seismology
git -C "$data" remote add origin https://github.com/wfcommons/WfInstances.git
git -C "$data" fetch -q --filter=blob:none --depth=1 origin 2ad063fa93db9e6803c34b5644ca91d175d061a4
git -C "$data" checkout -q --detach FETCH_HEAD
python3 records.py "$data"
```

Expect `planned, recorded, zero: 44230 44230 1555`. To compare the two revisions, use the temporary source checkout, virtual environment and schema from the [small exercise](README.md#reproduce-the-two-examples) in the same shell. The checkout commands below apply only to that disposable clone. We used Python 3.12.

```sh
git -C "$work/src" checkout -q --detach 8456231f1e33021b4c35f1d921ea631ec7dd094d
PYTHONPATH="$work/src" "$work/venv/bin/python" records.py "$data" --schema "$work/schema.json"
git -C "$work/src" fetch -q --depth=1 https://github.com/wfcommons/WfCommons.git bdff0d15d4e51adde294ebe3f072f50c09633a5d
git -C "$work/src" checkout -q --detach bdff0d15d4e51adde294ebe3f072f50c09633a5d
PYTHONPATH="$work/src" "$work/venv/bin/python" records.py "$data" --schema "$work/schema.json"
```

Each pair starts with `original`. The second line names the removed task. Read `changes` for differences by ID. A comparison with changes still prints its report. An unexpected input digest or invalid runtime stops the run.

Hermes Labs prepared this exercise with AI assistance and proposed the patch. The WfCommons team maintains the [source data](https://github.com/wfcommons/WfInstances) and [format](https://github.com/wfcommons/WfFormat). No maintainer endorsement is implied.
