# Did the prompt hook run?

Two synthetic Codex profiles show the same enabled Little Canary 0.6.0 prompt hook. **Which missed a block without warning?**

| Evidence | [Skipped](fixtures/skipped.json) | [Control](fixtures/working.json) |
| --- | --- | --- |
| Hook trust | Untrusted | Trusted |
| Checker calls | 0 | 1 |
| Checker decision | None | Block |
| Model stand-in calls | 1 | 0 |

Neither profile shows a warning. With **zero checker calls**, the prompt reached the model stand-in. One call blocked it in the working control.

From this folder, use Python 3.10+ and its standard library. The offline [reader](diagnose.py) prints a report from synthetic files. It never runs the hook or opens paths listed inside a profile.

**Skipped** · Expect exit 1 with **Hook silently skipped**.

```sh
python3 -I -B diagnose.py hook fixtures/skipped.json
```

If you observe this in your integration, stop before sending another prompt. Check the exact hook in `/hooks` for the job directory and repeat the blocking control.

**Working control** · Expect exit 0 with **BLOCK OBSERVED**.

```sh
python3 -I -B diagnose.py hook fixtures/working.json
```

After a successful block in your integration, try a benign control in the same directory to check that ordinary prompts can still reach the receiver.

Change only `trustStatus` to `trusted` in a copy of the first profile. The reader still reports a skip. Discovery describes the configuration. The dispatch counts show what happened in this test.

## Did the tool catalog change?

Compare the [original](fixtures/before.json) and [revised](fixtures/after.json) weather tools. Both snapshots describe the same fictional server.

```sh
python3 -I -B diagnose.py tools fixtures/before.json fixtures/after.json
python3 -I -B diagnose.py tools fixtures/before.json fixtures/before.json
```

The first exits 1. The report names the new `sunrise` tool and the changed `description` on `forecast`. Read the new wording and test whether the client still selects the intended tool before accepting the new baseline. The second exits 0 because the declarations match. A recorded call can tell you how the tool behaved.

The report includes SHA-256 hashes of the input files. Different formatting can change a hash while the declarations still match. The reader ignores tool order and object key order. Array order within a declaration matters.

## Check the evidence

Use invented inputs. Each profile pairs a `hooks/list` result for one job directory with a complete observation of one expected block. The dispatch fields summarize the checker, receiver and warning observations for that same prompt. The reader takes those observations as given. It cannot verify the origin of the record or predict a later run.

Use complete `tools/list` results, their response envelopes or a single-server snapshot wrapped in a one-element array. Match the server and endpoint yourself if the records omit them. A cursor means more pages remain. Collect the full list before comparing.

Exit 1 asks you to review the result. Exit 2 means the reader could not interpret the evidence, for example because an input was malformed, a catalog was incomplete or the two server identities differed.

Run the regression suite with `python3 -B -m unittest -q test_diagnose`. The hook exercise follows the [Little Canary host observations](https://github.com/hermes-labs-ai/little-canary/blob/v0.6.0/docs/host-capability-matrix.md#codex-cli--what-was-and-was-not-certified). The working control is a fictional comparison.
