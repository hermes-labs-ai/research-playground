# How can the same file have a median of 0 seconds and 30 seconds?

Two analysts summarize the [same 26 task records](https://github.com/wfcommons/WfInstances/blob/2ad063fa93db9e6803c34b5644ca91d175d061a4/nextflow/legacy/sarek-dirt02-001.json). One includes every recorded runtime. The other keeps only positive values. Which number should go in the report?

| Question | Rows used | Middle of the sorted values | Median |
| --- | ---: | --- | ---: |
| What was the median recorded task time? | 26 | Positions 13 and 14 both contain zero | 0 s |
| What was the median among positive times? | 11 | Position 6 contains 30 | 30 s |

The file contains 15 explicit zeros. Both answers are correct for their stated populations. Neither identifies the elapsed time of the whole workflow. The records alone cannot tell us why the timer returned zero.

**Try the reverse question.** If the median stays the same, did all the rows survive? In [another file](https://github.com/wfcommons/WfInstances/blob/2ad063fa93db9e6803c34b5644ca91d175d061a4/nextflow/legacy/viralrecon-dirt02-001.json) the median stays at one second even after the filter removes 60 of 203 rows.

## Check every JSON file in the collection

We compared the two medians within each file in [WfCommons WfInstances at 2ad063f](https://github.com/wfcommons/WfInstances/tree/2ad063fa93db9e6803c34b5644ca91d175d061a4). All 318 files used WfFormat 1.6. Every planned ID had exactly one execution row within its file, for 217,987 recorded task times. These are file-level counts summed across the archive. We did not deduplicate tasks across files.

| Files | Recorded zeros | Files with zeros | Files whose median changed |
| --- | ---: | ---: | ---: |
| Nextflow legacy (15) | 369 | 14 | 13 |
| Pegasus Montage (17) | 1,555 | 4 | 4 |
| All other folders (286) | 0 | 0 | 0 |
| **Total (318)** | **1,924** | **18** | **17** |

Every file retained at least one positive time. We used the middle sorted value for odd counts and the mean of the two middle values for even counts. These are observations about one archived revision. The [separate removal experiment](published.md) deliberately introduced missing rows in copies. This comparison uses only unedited inputs.

**A reporting rule.** Carry the planned count, recorded count and explicit zero count alongside each summary. Label a positive-only statistic and give its denominator. Keep the original identifiers if you need to prove which rows survived.

## Run the two-file lesson offline

[Download the timing RO-Crate](https://raw.githubusercontent.com/hermes-labs-ai/research-replay-labs/main/examples/workflow-runtimes/workflow-time.crate.zip)
and unzip it. Open **worksheet.html** in a browser. No installation or account is needed.
Which rows support the 30-second answer? Can you lose 60 rows without changing a median?

- Use **times.csv** in a spreadsheet. Group by run. The elapsed time repeats on every task row, so read it once per run.
- In the extracted folder, run `python3 -I -B check_times.py` with Python 3.10 or later to verify file hashes and reproduce both summaries.
- **ro-crate-metadata.json** links the files to the two original WfCommons records. The worksheet uses only sorted durations and run labels. Use the originals for task identities or event order.

<details>
<summary>Rebuild or validate the archive</summary>

Run from this repository directory. The builder checks both source hashes and writes a new ZIP. It never executes a workflow.

```sh
work=$(mktemp -d)
base=https://raw.githubusercontent.com/wfcommons/WfInstances/2ad063fa93db9e6803c34b5644ca91d175d061a4/nextflow/legacy
for name in sarek viralrecon; do
  file="$name-dirt02-001.json"
  curl -fsSL "$base/$file" -o "$work/$file"
done
python3 -B build_crate.py "$work" "$work/rebuilt.zip"
cmp workflow-time.crate.zip "$work/rebuilt.zip"
```

The separate [RO-Crate validator](https://github.com/crs4/rocrate-validator) may need a network connection to load the public context. With `roc-validator==0.14.0` installed, run `rocrate-validator validate -p ro-crate-1.2 workflow-time.crate.zip`. This tests the base metadata profile. The included Python checker tests the numerical claims. Neither establishes the precision of the original timers.

</details>

## Reproduce locally

From this directory, use Python 3.10 or later and the standard library. The download is about 100 MiB. The script reads the compressed archive without extracting files or running workflows.

```sh
curl -fL https://codeload.github.com/wfcommons/WfInstances/tar.gz/2ad063fa93db9e6803c34b5644ca91d175d061a4 -o wf-instances.tar.gz
python3 medians.py wf-instances.tar.gz
```

The output starts with the totals and lists both medians for all 18 files with zeros. The script checks the JSON paths and contents against a fixed digest. To reconstruct it, sort the lines consisting of the relative path, a tab, the lowercase SHA-256 of the raw file and a newline. Hash the concatenated UTF-8 lines with SHA-256. The outer archive directory is excluded.
