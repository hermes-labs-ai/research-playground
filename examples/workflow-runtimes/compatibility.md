# Is the mean 0.301 or 0.452 seconds?

The [published 619-task Montage run](https://github.com/wfcommons/WfInstances/blob/2ad063fa93db9e6803c34b5644ca91d175d061a4/pegasus/montage/montage-chameleon-2mass-02d-001.json)
records three `mBgModel` runtimes of 0.620, 0.516 and 0.388 seconds. Their mean is **0.508 s**.
In a private copy we removed the execution row for `mBgModel_ID0000173` (0.620 s),
kept the task in the plan and recomputed `execution.metrics.sumTaskRuntimesInSeconds`
as 1,602.663. That leaves two measurements totaling 0.904 s.

Each row below starts from that same edited copy. We exported it, reloaded the JSON
and ran `InstanceAnalyzer.build_summary(["mBgModel"])`. The check computes the
mean from the returned runtime samples. The export count covers the entire workflow.

| WfCommons revision | Exported rows | Reloaded `task.runtime` | Samples in seconds | Mean |
| --- | ---: | --- | --- | ---: |
| [8456231](https://github.com/wfcommons/WfCommons/tree/8456231f1e33021b4c35f1d921ea631ec7dd094d) | 619 | `0` | `[0, 0.516, 0.388]` | 0.301333 s |
| [daef609](https://github.com/wfcommons/WfCommons/commit/daef6098ff56d2f46482f191122e4525daa8c1b0) | 618 | `0` | `[0, 0.516, 0.388]` | 0.301333 s |
| [07ba0f5](https://github.com/wfcommons/WfCommons/commit/07ba0f58825dd8c36886da0b14bf6f5dfaa434c4) | 618 | `None` | `[0.516, 0.388]` | 0.452000 s |
| 07ba0f5 with `default_runtime=0` | 618 | `None` | `[0.0, 0.516, 0.388]` | 0.301333 s |

The [merge of PR #173](https://github.com/wfcommons/WfCommons/pull/173) preserved the omission in JSON.
Its [numeric fallback](https://github.com/wfcommons/WfCommons/blob/daef6098ff56d2f46482f191122e4525daa8c1b0/wfcommons/common/task.py#L123-L131)
still contributed a third value. The later experimental branch [skips missing runtimes by default](https://github.com/wfcommons/WfCommons/blob/07ba0f58825dd8c36886da0b14bf6f5dfaa434c4/wfcommons/wfinstances/instance_analyzer.py#L118-L127).
**0.452 s** answers the question about recorded times in this copy. Filling the gap
with zero gives a different denominator. Neither calculation recovers the removed time.

## Check a numeric caller

At 07ba0f5, `sum(task.runtime for task in tasks)` raises `TypeError` when a runtime
is missing. The merge's `has_execution` flag is gone. To count recorded times for
one prefix with this API, keep explicit zeros and handle an empty sample.

```python
tasks = [t for t in instance.workflow.tasks.values() if t.name.startswith("mBgModel")]
times = [task.runtime for task in tasks if task.runtime is not None]
mean = sum(times) / len(times) if times else None
```

Earlier revisions already expose zero for a missing row. For a comparison across
versions, keep the input and [compare execution rows by ID](README.md#check-a-conversion).
An older export alone may have lost the distinction.

## Reproduce

Run the first [WfInstances setup block](published.md#reproduce) to set `$data`
and check the files. Then run this in the same shell from the exercise directory
with [uv](https://docs.astral.sh/uv/) and curl. For just the [two-task example](README.md),
skip the data setup and omit `--instances "$data"`.

```sh
(
set -e
work=$(mktemp -d)
curl -fsSL https://raw.githubusercontent.com/wfcommons/WfFormat/v1.6/wfcommons-schema.json -o "$work/schema.json"
for rev in 8456231f1e33021b4c35f1d921ea631ec7dd094d \
           daef6098ff56d2f46482f191122e4525daa8c1b0 \
           07ba0f58825dd8c36886da0b14bf6f5dfaa434c4
do
    uv run --python 3.12 --with "git+https://github.com/wfcommons/WfCommons.git@$rev" \
        python compatibility.py "$work/schema.json" --instances "$data"
done
)
```

[The check](compatibility.py) verifies the schema digest and [all 28 file hashes and counts](records.csv).
It compares execution rows by ID and analyzer samples by value, including repeats.
Each missing runtime at 07ba0f5 also gets a second summary with `default_runtime=0`,
then a third with defaults. A changed task, a zero leaking into the default summary
or an unexpected result stops the run.

Two controls help interpret the result.

* A missing synthetic `report` produces `[]` at 07ba0f5, with no minimum, maximum
  or fitted distribution. An explicit zero produces `[0]`.
* In each of the [four separate zero-removal copies](published.md), the sum stays
  fixed. In `10d-001`, the `mProject` group goes from 768 to 767 observations at
  07ba0f5. All 116 remaining zeros count. The mean rises from 25.482457 to
  25.515681 seconds. Both earlier revisions still count 768. In `02d-001`,
  `mImgtbl` goes from three zeros to two, so even the mean stays unchanged.

Only controlled edits introduced omissions. The comparison covers pinned development
commits and says nothing about the prevalence of missing times in published runs.
