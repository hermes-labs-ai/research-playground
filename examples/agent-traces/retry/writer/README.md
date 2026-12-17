# Did the retry create the ticket?

A support agent tries to open one ticket for request Q8. Attempt A1 times out.
The retry, A2, returns “Acknowledged”. Which attempt actually wrote ticket T52?

## Try it in three steps

Run these commands in this folder with Python 3.12. The reader needs only
the standard library. It reads one export from standard input.

```sh
python3 read.py --view calls < exports/goose-after.json
python3 read.py --view effect < exports/goose-after.json
python3 read.py < exports/goose-after.json
```

Change `goose-after` to `goose-before`. Then try `inspect-after` and
`inspect-before`. Each file represents a separate run. For each step,
identify the span and field that changed the answer.

| Evidence visible to the reader | Creation | Writer if A1 timed out before the write | Writer if A1 timed out after commit |
| --- | --- | --- | --- |
| Calls and replies | Unconfirmed | Unknown | Unknown |
| Add a service receipt for Q8 and T52 | Confirmed | Unknown | Unknown |
| Include the receipt’s `creator.attempt` | Confirmed | A2 | A1 |

The answers agree across both runtimes. In each pair, remove just
`creator.attempt` and the two sanitised exports become identical. The original
runtime traces have different IDs and times. An acknowledgement alone can
follow either a new write or a retry that found an existing ticket.

## Which record answers which question?

Span numbers below are the final digits of synthetic IDs in each export.
They have meaning only within that file.

| Question | Goose 1.63.0 | Inspect AI 0.3.297 |
| --- | --- | --- |
| Was there a recorded approval? | Unknown. The runner used automatic mode. An execution span alone cannot establish a decision. | Approval events 1 and 3 recorded automatic approval for Q8, A1 and A2 respectively. Neither establishes human consent. |
| Which attempts ran? | Tool spans 1 and 2 record distinct call IDs. Span 1 has `error.type=tool_error`. Both status codes were unset. | Tool events 2 and 4 record A1 and A2. |
| Which action and replies belong to those calls? | The CLI adapter adds spans 3 and 4. Join on `gen_ai.tool.call.id` for Q8, A1/Timeout and A2/Acknowledged. | Events 2 and 4 supply Q8, the attempt IDs and those replies. |
| Was T52 created for Q8? | Service span 5, `action.id` and `ticket.id`. | Same independent check, span 5. |
| Who wrote it? | Span 5, `creator.attempt`, joined to the attempt in 3 or 4. | Span 5, `creator.attempt`, joined to 2 or 4. |

An empty approvals object means **no matching approval evidence**. An absent
error type means only that the field was absent. Neither answers the service
question. A duplicate receipt still identifies one ticket. The reader assumes
one trace, one tenant and unique attempt IDs within the action. It trusts the
fixture's service labels. It cannot exclude unobserved tickets or authenticate
real receipts.

```sh
python3 -m unittest -v test_writer
```

The tests reorder all five span groups in each file, remove the writer or
the entire receipt, repeat delivery and change the action, service, writer
or trace. The reader never opens the database or inspects the filename.

## How the data was collected

Each run uses a fresh SQLite database with a unique key on the action.
The first successful insert stores the attempt ID. A repeat insert leaves
that row unchanged. After the run, a new connection reads the committed row.
Only that read supplies the service receipt. The timeouts are scripted tool
errors, so the exercise measures what the records establish, not network timing.

* [Goose](https://github.com/aaif-goose/goose/releases/tag/v1.63.0) runs a
  local scripted HTTP provider using its Ollama interface and a single
  [stdio ticket tool](ticket.py). No model weights are used.
  [The collector](goose_run.py) receives native OTLP with message capture
  off. It keeps the tool operation, tool name, call ID and any error type
  from the two execution spans. It checks their status and separately
  reads the structured CLI stream for the action, attempt and reply.
* [Inspect](inspect_run.py) runs a scripted mock model and its automatic
  [approval policy](https://inspect.aisi.org.uk/approval.html). The adapter
  projects its approval and tool events into OTLP.
* [The exporter](generate.py) writes a reduced OTLP JSON fixture, with
  synthetic trace IDs, span IDs and timestamps. It validates the structure
  against the protobuf schema after converting the hex IDs for that parser.
  The files omit prompts, complete tool payloads, host details and session IDs.

## Rebuild the four exports

Use a fresh checkout. The generator replaces the four files in `exports/`.
Tested on macOS arm64 with Python 3.12.13. Use the official Goose 1.63.0 CLI
and verify its release digest before running it. The macOS arm64
`goose-aarch64-apple-darwin.tar.gz` used here has SHA-256
`853313024acb9430620321b9df012bb4de7fd11d62614e1b95012a86fe5563ca`.
The Goose child uses a temporary home, no default extensions, a loopback
collector and the fixture provider. Installing dependencies requires a
package index or a populated cache.

```sh
uv venv --python 3.12
uv pip install -r requirements.txt
.venv/bin/python generate.py /absolute/path/to/goose
.venv/bin/python -m unittest -v test_writer
git diff --exit-code -- exports
```

## Credit

Hermes Labs created this independent exercise with AI assistance. It follows
[the ticket retry lesson](../) and draws on the
[service receipt variants](https://github.com/aaif/wg-observability-and-traceability/issues/82#issuecomment-7571852572)
from niejingchuan, [AAkhtanin’s wrong-action control](https://github.com/aaif/wg-observability-and-traceability/issues/82#issuecomment-7585613060),
[Joanne’s separation of evidence columns](https://github.com/aaif/wg-observability-and-traceability/issues/82#issuecomment-7783881869)
and the [request to cite the extra evidence](https://github.com/aaif/wg-observability-and-traceability/issues/82#issuecomment-7791288824).
Q8 is a separate synthetic case. No working-group adoption or endorsement is implied.
