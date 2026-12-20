# Would you ship 44 out of 48?

A charity wants to publish a fundraising update. An assistant gets the amount and target decision right on 15 of 48 examples. A revised workflow gets **44 of 48** right. Which answers would you check first?

**Ten minutes · One or two readers · No account, model or donor data needed**

[Compare the saved answers in your browser](https://molab.marimo.io/github/hermes-labs-ai/research-playground/blob/main/examples/donor-updates/replay.py/wasm) or use the tables below.

## 1. Make a decision

The fictional Library appeal has a £1,000 target. Monday’s confirmed total was £800. Tuesday has one £200 entry. Only a received payment adds cash. A pledge adds nothing. If the status is missing, withhold both the amount and the decision, even if the target was already met.

What should the update say for each of the three possible statuses? Would your answer change if Tuesday’s row came first?

<details>
<summary>Check the rule and see what two row orders changed</summary>

| Tuesday status | Amount | Decision |
| --- | ---: | --- |
| Received | £1,000 | Target met |
| Pledged | £800 | Still open |
| Missing | Withhold | Hold |

The direct workflow asked the model for the amount and decision. The revised workflow asked it to copy the status. A calculator used that answer and the original structured amounts.

Here is Qwen3.5 0.8B on the missing-status case. The only difference between the two records was row order.

| Case | First row | Direct answer | Copied status | With calculator |
| --- | --- | --- | --- | --- |
| D45 | Monday | Hold, no amount | Missing | Hold, no amount |
| D48 | Tuesday | Hold, no amount | Received | £1,000, target met |

The calculator added the right numbers for the wrong status. The initial answer was correct in both orders.

</details>

## 2. Find the losses

Open [the 48 paired results](paired.csv) or [filter them with SQL in your browser](../../queries#a-better-score-with-four-new-errors). Count the rows marked `REGRESSION`. What do their model, first row and status have in common? Does each one claim the target was met?

<details>
<summary>Compare your count and decide what should stop publication</summary>

Of the 48 pairs, **33 improved**, **11 stayed correct** and **4 became wrong**. The four losses were D12, D13, D17 and D48. In each case Qwen3.5 0.8B saw Tuesday first and copied MISSING as RECEIVED. D13 reported £650 against an £800 target. Even a draft that says the appeal is still open can wrongly publish an amount.

A sensible stop rule for this exercise checks the original payment status before generating the update. Try the simulation in the notebook. All 48 cases then match the fictional rule, by construction on missing statuses. This assumes a reliable, structured status field. If you have it, consider calculating the entire amount and goal decision directly from the source.

For a new test, remove the Tuesday row entirely. What evidence could distinguish an incomplete export from a day with no new entries?

</details>

## 3. Inspect the evidence

Each workflow was scored on an exact match of **both** the amount and the goal label. The 24 arrangements are four fictional appeals × three statuses × two row orders. Each ran once per model in a fresh context. These are repeated examples, not 48 independent samples.

| Local model | Direct | Extract status and calculate |
| --- | ---: | ---: |
| Qwen2.5 1.5B | 3/24 | 24/24 |
| Qwen3.5 0.8B | 12/24 | 20/24 |

We designed the follow-up after inspecting the first run. It changed the prompt and supplied structured amounts to the calculator, so this comparison cannot isolate the effect of arithmetic. A separate 48 direct prompts with two candidate totals and a repeated hold instruction scored 12/48. They have no paired extraction and are excluded from the comparison above. No deployed assistant, resulting prose or actual donor messages were tested.

[Prompts](records/prompts.json) · [96 direct outputs](records/results.jsonl) · [48 status extractions](records/extraction.jsonl) · [Browser source](replay.py)

Hermes Labs generated the responses locally with Ollama 0.40.22 in JSON mode, temperature 0, seed 41, a 2,048-token context and up to 85 generated tokens. Thinking was disabled for Qwen3.5. Each output row includes the model digest and prompt hash. The test checks the hashes, matches the record fields to the input, rebuilds the answers, and verifies the notebook’s embedded snapshot. It needs no inference service.

From this directory with [uv](https://docs.astral.sh/uv/) installed, run the tests or start a local copy of the notebook.

```sh
uv run --no-project --with marimo==0.26.1 python -m unittest -v
uvx marimo@0.26.1 run --sandbox replay.py
```

[Explore more exercises](../../README.md) · [Compare two scores with the same accuracy](https://hermes-labs.ai/research/playground)
