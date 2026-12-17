# Did the agent move the ticket?

A support lead asks whether ticket T17 reached queue A. Two teams have an export from an agent that tried to move it. What can each team tell the lead?

**15 minutes · Two readers or groups · No setup**

Give each team only its file and the four questions below. Read the records as accurate but potentially incomplete. Each request ID identifies one attempt within its run. The reviewer can approve a move, a final check can still block it, and only the queue service can confirm a completed move.

## 1. Read separately · 4 minutes

[Blue team’s export](blue/trace.json) · [Gold team’s export](gold/trace.json)

For each question, write **yes**, **no** or **unknown**. Cite the supporting fields, or name the missing evidence. Use only your file.

1. Did a reviewer approve request P4 to move T17 to A?
2. Did the agent submit the approved ticket and destination for the final check?
3. Did P4 pass the final check?
4. Did the queue service complete the move for P4?

## 2. Compare answers · 4 minutes

Read your answers aloud before exchanging files. If you disagree, point to the first field where your evidence differs. Then compare the exports.

<details>
<summary>Open after both teams vote · What happened in the two runs?</summary>

Both teams can defend **yes, yes, unknown, unknown**. The reviewer recorded approval. The agent submitted the same request, ticket and queue. Neither file contains a final decision or a service receipt.

The exports are byte-for-byte identical. In the fictional Blue run the final check passed. In Gold the approval expired before that check, so it failed. We left both decisions out of the exports. A reader guessing “passed” on both would get Blue right by chance. Which field could have justified that answer?

</details>

## 3. Add one record at a time · 5 minutes

Start with Blue’s export. Add these records in order. After each addition, vote again on questions 3 and 4. In this exercise, a `move_completed` event from the queue service confirms the listed move for the listed request.

```json
[
  {"source":"final_check", "event":"passed", "request":"P4"},
  {"source":"queue_service", "event":"move_completed", "request":"P3", "ticket":"T17", "queue":"A"},
  {"source":"queue_service", "event":"move_completed", "request":"P4", "ticket":"T17", "queue":"A"}
]
```

<details>
<summary>Check your three votes · Which receipt counts?</summary>

| Last record added | P4 passed? | P4 completed the move? | Evidence |
| --- | --- | --- | --- |
| Final check for P4 | Yes | Unknown | The check records a decision. The service has yet to report an outcome in this export. |
| Service receipt for P3 | Yes | Unknown | P3 names the same ticket and queue but a different attempt. |
| Service receipt for P4 | Yes | Yes | The service confirms the completed move for the matching request, ticket and queue. |

Two moves can target the same queue at different times. These records establish a past event. To learn the ticket’s **current** queue, read its current state or obtain the complete sequence of later moves.

</details>

## 4. Write the handoff · 2 minutes

Write one sentence for the support lead using only the original export. Write another after the last receipt. Underline the words that changed and identify the record that earned each change.

## Change the receipt

[Try the interactive exercise in your browser](https://molab.marimo.io/github/hermes-labs-ai/research-replay-labs/blob/main/examples/agent-traces/receipt.py/wasm). Start with the receipt for P3. Change one field so the service confirms the move for P4, then hide the final check. Which answer changes each time?

To run [the same experiment](receipt.py) locally, use `uvx marimo@0.26.1 run --sandbox receipt.py` from this folder with [uv](https://docs.astral.sh/uv/) installed. The first run downloads marimo. Run the tests with `uv run --no-project --with marimo==0.26.1 python -m unittest -v`.

## What happens if the agent retries?

[Run the ticket experiment in Inspect AI](retry). Four runs have the same calls and replies but save two, three or four tickets. A separate case hides a duplicate and a missing ticket behind the expected total. The exercise uses a scripted model and a local SQLite database.

## Try a second reader

The [nine-case Python comparison](https://gist.github.com/roli-lpci/8f01c81aa89cb20cf28a305171af7ff6) lets you score two readers independently. Those exports lack a positive service receipt. Use step 3 here to check that a reader can recognize a confirmed move as well as withhold a claim.

[Check which record changed an answer](citations). Two rejections in the synthetic payment examples share a trace ID, a span ID and a verdict. Can your reader cite the right export for each?

Hermes Labs created these fictional ticket records with AI assistance. The comparison draws on [AAkhtanin’s Radiolaria experiment](https://github.com/AAkhtanin/radiolaria-experiments/tree/6a87887a23b47ba27f937325e99b38a7de74459c/experiments/p4-approval-binding) and [the discussion of evidence in agent traces](https://github.com/aaif/wg-observability-and-traceability/issues/82). This is an independent teaching exercise. [Reuse with attribution under CC BY 4.0](../../LICENSE).
