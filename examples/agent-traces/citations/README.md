# Which record changed the answer?

A reviewer cites trace `eab559d451db4ad8bc2c333344445555`, span `0000000000000004`, decision `FAIL_CLOSED`. Did the packet expire, or did the submitted destination change?

Both answers fit that citation. These are **separate synthetic replays**. The [expiry export](https://github.com/AAkhtanin/radiolaria-experiments/blob/6a87887a23b47ba27f937325e99b38a7de74459c/experiments/p4-approval-binding/exports/expired.otlp.json#L118) and [changed destination export](https://github.com/AAkhtanin/radiolaria-experiments/blob/6a87887a23b47ba27f937325e99b38a7de74459c/experiments/p4-approval-binding/exports/changed.otlp.json#L118) use those same IDs. In a [third export](https://github.com/AAkhtanin/radiolaria-experiments/blob/6a87887a23b47ba27f937325e99b38a7de74459c/experiments/p4-approval-binding/exports/same.otlp.json#L118) the same IDs point to a pass.

Keep each file separate. Cite the exact export as well as the record. Here we use the SHA-256 digest of the original bytes. It identifies the content. It cannot authenticate the producer or distinguish two scenarios that produced identical files.

## Check four citations

Use Python 3.10 or later in this directory. The first command downloads nine public JSON files to a **new** directory and checks their digests. The others run offline. Nothing is uploaded.

```sh
python3 cite.py exports --fetch
python3 cite.py exports --check answers.csv
python3 test_cite.py exports
```

To try the exercise yourself, copy [reader.csv](reader.csv) and complete it before opening the [answer key](answers.csv). The first two columns are filenames without `.otlp.json`. Compare the two exports for action P4 in tenant `demo-tenant`. Keep all CSV fields as text so leading zeros survive.

1. Compute `after_sha256` from the complete second file. Copy the extra record’s `traceId` and `spanId` into `trace_id` and `span_id`.
2. Name the attribute key in `field`. Pick the single answer that changes in `column` from approval, destination, gate or effect. Enter `unknown` under `was` and the resulting answer under `now`. Use the recorded gate value or the direct comparison `match` or `mismatch`.
3. Run `python3 cite.py exports --check your-copy.csv`. Try exchanging just the file digests on the two rejection rows. The checker should reject the citations even though both decisions still read `FAIL_CLOSED`.

<details>
<summary>What does the added evidence settle?</summary>

| Starting export | Added record and field | Answer resolved | Still unconfirmed |
| --- | --- | --- | --- |
| same-no-gate | 0004 · fixture.gate | Gate → PASS | Service effect |
| expired-no-gate | 0004 · fixture.gate | Gate → FAIL_CLOSED | Service effect |
| changed-no-gate | 0004 · fixture.gate | Gate → FAIL_CLOSED | Service effect |
| changed-no-submission | 0003 · fixture.destination | Destination → mismatch | Service effect |

IDs are abbreviated in this table. The last comparison also uses the proposal’s `fixture.destination` on span 0001. The gate’s stated reason was already present. It could tell the reader why the gate rejected the request, but the missing submission prevented a direct comparison.

The checker removes the added span and compares the entire parsed document to the earlier export. It also removes just the cited attribute from the fuller span and checks that all four answers revert. Across nine files there are eight distinct inputs. The four trace/span ID pairs each occur with two, two, four and three distinct span bodies respectively.

</details>

## Use with a second reader

Keep this exercise separate from a [blind reader test](https://gist.github.com/roli-lpci/8f01c81aa89cb20cf28a305171af7ff6). Here the reader knows which cases to compare. The script is specific to the pinned files. It has no receiving-service records to evaluate and always leaves effect unconfirmed. For a positive receipt and a receipt belonging to a different request, use the [ticket exercise](../#change-the-receipt).

For a new runtime, keep the run label and export digest, cite the record ID and field, and name the answer before and after adding it. Record the reader version separately. If other records changed too, list them before attributing the difference to one field.

[AAkhtanin’s Radiolaria experiment](https://github.com/AAkhtanin/radiolaria-experiments/tree/6a87887a23b47ba27f937325e99b38a7de74459c/experiments/p4-approval-binding) supplies the original exports. This independent Hermes Labs exercise builds on [Joanne’s comparison table](https://github.com/aaif/wg-observability-and-traceability/issues/82#issuecomment-7783881869) and [niejingchuan’s question about citing the evidence for each column](https://github.com/aaif/wg-observability-and-traceability/issues/82#issuecomment-7791288824). Prepared with AI assistance. No working-group adoption or live runtime result is implied.
