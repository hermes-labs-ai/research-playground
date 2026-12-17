# Two jobs reported success. Which one has a missing record?

A scheduled job should create one record within five minutes. The runner reports success for S4 and S7. Neither has a matching row in the destination export. Should you count both as missed?

| Job | Due (UTC) | Deadline | Runner | Destination export complete through |
| --- | --- | --- | --- | --- |
| S4 | 09:30 | 09:35 | Complete | 10:00 |
| S7 | 10:00 | 10:05 | Complete | 10:00 |

Pick an answer before running the check. The eight jobs in [example.json](example.json) are fictional.

## Run the exercise

Use Python 3.10 or later in this folder. No network, account or packages are needed.

```sh
python3 reconcile.py
```

The report shows distinct attempts, the subset marked complete, and distinct destination records by the deadline. A dash means no matching entry was observed. The last column lists records created after the deadline.

<details>
<summary>Why do the two jobs get different answers?</summary>

**S4 is missing at its deadline. S7 is unknown.** The export covers every minute of S4’s window. For S7 it stops just as the window opens. Runner success alone cannot tell you what reached the destination.

**Try changing one fact.** Copy the example to `later.json`. In the top-level `coverage` object, change only the `records` timestamp from `2026-12-10T10:00:00Z` to `2026-12-10T10:05:00Z`. Run `python3 reconcile.py later.json`. Only S7 changes. Its result becomes missing without adding or removing a single row. For a real export, only advance coverage when the source confirms completeness.

</details>

## Three ways a count can mislead

- **S2 and S3** both retried after a timeout. S2 has two copies of R2, one distinct record. S3 has R3 and R4. Two distinct IDs already disprove exactly one, even in a partial export.
- **S5** has no recorded attempt. Starting with the runner log would omit this job. A record for X9 has no slot on the supplied schedule and stays separate.
- **S6** missed the 09:55 deadline. The destination created R5 at 09:58. Check for late records before considering a retry. **S8** is still pending at the 10:12 snapshot because the deadline is 10:15.

## Check a local fixture

Use one workflow, an independently established schedule and one expected record per slot. Supply a local JSON file in the shape of the example. Replace identifiers with stable pseudonyms and omit payloads and credentials. The report includes the IDs you supply.

- Each scheduled occurrence has a unique `slot` and due time. Times use UTC to the second. The exercise assumes no early starts and a shared clock. Each attempt has one snapshot row with a unique ID and a status of `started`, `failed`, `timeout` or `complete`. An attempt time records the reported status. A destination time records creation.
- Each export has its own inclusive coverage timestamp, measured from the first slot. Use `null` when completeness is unknown. A last observed event cannot prove coverage. The checker trusts these declarations.
- The tool joins on slot IDs. Within each export it collapses identical copies of an ID and rejects conflicting versions. `missing` means zero by the deadline in a covered window. `unknown` means a closed window with insufficient coverage. One observed row in a partial export cannot prove uniqueness.
- Use `--json` to see the execution and destination classifications separately, including late attempts and the flag for multiple records across the entire snapshot. The checker cannot determine the cause, validate the record contents or establish that a retry is safe.

```sh
python3 reconcile.py --json example.json
python3 -m unittest -q
```

A successful run exits with 0 even if it finds gaps. Invalid input exits with 2. To explore what happens when two requests receive the same acknowledgements, try the [ticket retry exercise](../agent-traces/retry).
