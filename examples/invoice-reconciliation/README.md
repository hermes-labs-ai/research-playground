# Can four rows and the same total hide a lost invoice?

A fictional team moves its invoice records into a new system. The export still has four rows and totals $1,000. The team is about to sign off. Would you let it?

| Invoice in source | Amount | Invoice in target | Amount |
| --- | ---: | --- | ---: |
| A | $100.00 | A | $100.00 |
| B | $250.00 | B | $250.00 |
| C | $250.00 | B | $250.00 |
| D | $400.00 | D | $400.00 |

Before you run the check, write down which invoices you would ask the team to investigate. If the target drives payments, an extra row could pay one invoice twice while another goes unpaid.

## Run the check

Open a terminal in this folder and run the script with Python 3. It uses the built-in SQLite module and a temporary in-memory database.

```sh
python3 replay.py
```

All four cases pass the count and sum check. The invoice-level check, printed as `acceptance gate`, gives these results.

| Case | Result | Evidence |
| --- | --- | --- |
| As loaded | Fail | C is missing. B appears twice. |
| Repaired | Pass | Every source invoice arrived once with the original amount. |
| C replaced by E | Fail | C is missing. E has no source invoice. |
| $5 moved from A to D | Fail | The amounts on A and D changed. |

The script exits successfully when it sees these four expected outcomes. Three of the loads deliberately fail the acceptance check.

## Why the results differ

B and C each carry $250. Replacing C with another B preserves the row count and the amount total. Moving $5 from A to D also preserves both totals. To see where the records differ, compare the source and target by invoice ID.

1. Find source IDs that have no matching target row.
2. Group the target by ID and flag IDs that appear more than once.
3. Find target IDs that have no matching source row.
4. Compare the amounts on matching IDs. The script stores amounts as integer cents.

The SQL for each rule is in [`replay.py`](replay.py). Each query lists the invoices it flags. The gate passes when all four lists are empty.

## Change one input

Copy the script to `my_replay.py`. In `SOURCE`, change C from `25000` to `26000` and leave `LOADED` alone. Predict what changes in the first case, then run `python3 my_replay.py`.

<details>
<summary>Check your prediction</summary>

The target now totals $10 less than the source. The count and sum check fails. The invoice-level check still identifies the same missing C and duplicate B. The replay exits with code 1 because its expected results are for the original data.

</details>

## Apply the idea

Start with a source export you can account for. Name the columns that identify a record and the fields you expect to preserve. This exercise assumes a complete export and compares only invoice IDs and amounts. A pass establishes agreement on those fields for the supplied rows. Source accuracy, intentionally transformed amounts and delivery timing need their own checks.
