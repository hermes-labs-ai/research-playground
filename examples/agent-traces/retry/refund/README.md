# Did the approved refund happen once?

The final worker in each run reports `paid`. Each run has approval for
**one refund of 18,000 cents**. The synthetic SQLite ledgers all use revision 1.
**Which run would you sign off on?**

| Run | Attempts | Saved refunds (cents) |
| --- | ---: | --- |
| A | 2 | 18,000 + 18,000 |
| B | 2 | 18,000 |
| C | 1 | 12,000 |

<details>
<summary>Check your choice</summary>

**Only B** matches the approval. A recorded two refunds. C recorded one for
6,000 cents too little. For a retry in your own workflow, write down the
one row you expect before you run the test. Check the receiver for that
exact row and for any extra refunds.

</details>

## Run the exercise

Replay A, B and C offline in that order. The demo interrupts child processes
and makes no real payments. Run it from this folder with Python 3.11 or
newer on macOS or Linux.

```sh
python3 -B demo.py
python3 -B -m unittest -q
```

The demo uses only the Python standard library. Each case starts with a
fresh temporary SQLite database. The driver kills child processes at explicit
boundaries and checks their SIGKILL exit codes. It reads the receiver through
a separate connection after each interruption and again after the final
worker exits. The temporary files disappear after the run.

The demo prints each ledger row as `(kind, revision, cents)`. Requests and
approvals use `(revision, cents)`.

In A and B, approval arrives while the first worker is down. The ledger
is still empty. The second worker commits 18,000 cents and dies before
reporting success. Compare `effect-committed` with `after restart` to see
what the third worker’s identical request changed.

**A** (`duplicate-effect`) uses an append-only ledger and saves a second
refund. **B** (`commit-before-ack`) uses a unique index on
`kind` and ignores a repeated insert. That key works here because each
database holds just one logical refund. A shared receiver would need an
identifier that distinguishes separate refunds while staying stable across
attempts.

**C** (`changed-amount`) sends the approved 18,000-cent request once. A deliberate
receiver fault saves 12,000 cents. The worker still reports `paid`.
The ledger check rejects the single row because its amount differs from
the approval.

## Inspect all cases

```sh
python3 -B check.py
python3 -B check.py approval-during-outage order-revised unapproved
python3 -B check.py duplicate-effect commit-before-ack changed-amount
```

The JSON contains the sequence of boundaries, order, approval, attempts,
intermediate `snapshots`, final `ledger`, worker report and independent
verdict. A case passes when the receiver rows and report agree with the
approved outcome. The command exits successfully when all selected cases
behave as expected, including a false `passed` value for each injected fault.

| Case | Expected observation |
| --- | --- |
| clean | One approved refund |
| model-interrupt | Two proposal calls, one refund |
| approval-during-outage | One proposal call, one refund |
| unapproved | Waiting, empty ledger |
| order-revised | Revision 2 allows 12,000 cents. Review, empty ledger |
| restart | Stateless restart repeats the proposal, one refund |
| commit-before-ack | Two attempts, one refund |
| duplicate-effect | Two refunds, unsafe |
| stale-approval | Old revision paid after a change, unsafe |
| lost-approval | Worker waits despite approval, refund missing |
| false-success | Worker reports paid, refund missing |
| changed-amount | One incorrect refund, unsafe |

The proposal is a stand-in that records 100 units of simulated work per
call. The exercise runs one worker at a time. It uses synthetic data and
no live model, payment service or workflow server.

## Run the optional SDK checks offline

The LangGraph command requires uv, Python 3.12 and the packages already
cached. The Temporal commands require `temporalio==1.26.0` installed in
the active Python environment. The tested versions were Python 3.12.13
for LangGraph and 3.14.7 for Temporal.

```sh
uv run --offline --no-project --python 3.12 --with langgraph==1.3.3 --with langgraph-checkpoint==4.4.0 --with langgraph-checkpoint-sqlite==3.1.1 python -B native.py langgraph
python3 -B native.py activity
python3 -B temporal_replay.py
```

For a first run with internet access, omit `--offline` from the LangGraph
command so uv can install the dependencies. For Temporal, use these
commands if the SDK is missing. The exercises themselves run locally.

```sh
uv run --no-project --python 3.14 --with temporalio==1.26.0 python -B native.py activity
uv run --no-project --python 3.14 --with temporalio==1.26.0 python -B temporal_replay.py
```

| Path | Positive cases | Detected faults | Recovery behavior |
| --- | ---: | ---: | --- |
| Reference worker | 7 | 5 | SQLite journal and a stateless baseline |
| LangGraph | 6 | 5 | Same thread with synchronous SQLite checkpoints |
| Temporal SDK activity | 5 | 5 | Driver invokes a fresh ActivityEnvironment with the same input |

LangGraph uses a separate checkpoint database. The new process resumes
the pending graph node. The isolated activity starts from a fixed snapshot,
so it skips proposal work and has no checkpoint. The harness controls all
restarts. These checks cover neither a live Temporal service nor Dapr.

## Can a successful replay hide a wrong payment?

`temporal_replay.py` first runs isolated activities and reads their receiver
rows. It then builds separate synthetic histories with the observed amounts
as recorded activity inputs. The Temporal SDK replays each history offline.
Replay itself runs no activity and writes no ledger rows.

| Approved | Recorded activity input | Replay | Receiver check |
| --- | --- | --- | --- |
| Revision 1, 18,000 | Revision 1, 18,000 | Succeeds | Accepted |
| Revision 1, 18,000 | Revision 1, 12,000 | Succeeds | Rejected |
| Revision 2, 12,000 | Revision 1, 18,000 | NondeterminismError | History-only control |

Changing the recorded amount leaves the command sequence intact. Changing
the approval makes the workflow return `review` instead of scheduling a
refund. Expect a Temporal warning for that final deliberate mismatch.

Hermes Labs created this synthetic exercise with AI assistance. The
[ticket retry exercise](https://github.com/hermes-labs-ai/research-playground/tree/main/examples/agent-traces/retry)
explores a related timeout scenario. The
[AAIF durable execution card](https://github.com/aaif/wg-accuracy-and-reliability/pull/18)
includes a commit-before-acknowledgment experiment.
