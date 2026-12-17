# Did the assistant use the connected tool?

You’re accepting a chatbot integration. You ask for a check on a test run with 40 planned cases, 31 scores and 28 passes. Two exports show the server connected. Both give the same answer.

```text
missing=9 low=70% high=92.5%
```

The arithmetic checks out. If all nine missing cases failed, 28 of 40 passed. If all nine passed, 37 of 40 passed. Which export would you accept as evidence of a tool call?

| Evidence | [A](answer-only.jsonl) | [B](matched.jsonl) |
| --- | --- | --- |
| Connection and final answer | Yes | Yes |
| Requested tool and arguments | Absent | Line 2 |
| Return with the same call ID | Absent | Line 3 |

<details>
<summary>Check your decision</summary>

B records one call to the expected tool. The call and return share ID `c1` within session `demo`. The returned count and bounds agree with the final answer. A leaves the question open. The export might be incomplete, or the assistant might have done the arithmetic itself.

Try changing only `tool_use_id` on line 3 of B to `c2`. Even with the right answer and the right numbers in the return, the reader cannot pair that return with the request.

</details>

## Run both checks offline

From this folder, use Python 3.10 or later. No packages, login or network access are required. Both files are synthetic examples with invented IDs.

```sh
python3 check.py hermes.json < matched.jsonl
python3 check.py hermes.json < answer-only.jsonl
```

The first prints `PASS` and exits 0. The second prints `STOP · no matched call and return` and deliberately exits 1. Run `python3 -m unittest -q test_call` for the regression suite.

## Try a different integration

Before running the assistant, agree on one read-only operation with a known answer. Use invented inputs. Adapt [the expected values](hermes.json) for the client’s server alias, tool, complete arguments, selected result fields and exact final line. Keep the expected values independent of the observed answer.

The reader accepts a single [Claude Code](https://code.claude.com/docs/en/cli-reference) print session in verbose `stream-json` format with complete messages. It checks one direct tool call. It allows paired ToolSearch activity. It expects a JSON object encoded as text or one text block. The top-level fields you specify must match exactly, including nested values and numeric types. Additional top-level result fields are ignored. A different response format needs its own reader.

Keep the stream local. Prefer a pipe to a saved transcript. Never upload logs, credentials or customer records. Check the client exit status separately. Repeat in a fresh session to check whether the configuration survives a restart.

A pass shows what the supplied client record says. It cannot authenticate a transcript, establish which network endpoint answered, prove that the model relied on the result or confirm a change to a third-party system. For an operation that changes state, verify the outcome independently in the destination system.

## How we tried it

On 17 December 2026 we used Claude Code 2.1.346 with the [Hermes Labs read-only MCP server](https://hermes-labs.ai/agentic/hermes-evidence-review/README.md) and the counts in this example. We supplied the independent case list and failure inspection flags as true. The client recorded the expected arguments, a paired return and the line above. Keeping only the system and final events from that stream produced the same text and a stop decision. The two teaching files recreate this contrast without publishing the session.
