# Did the ticket lookup run?

A support assistant asks for ticket R42. The next request contains a notice saying the ticket was withheld. Can you tell the support lead that the lookup never ran?

## Compare the evidence

We used the same synthetic ticket, padded with periods to vary its length. The example sets a 20,000-character limit. Each row below ran twice, once with Agno’s `run` and once with `arun`. A simulated provider asked for the ticket and accepted the reply. No live model or customer records were involved.

| Ticket length | Result hook | Tool calls per run | Tool output in request two |
| ---: | --- | ---: | --- |
| 42 | On | 1 | Original 42 characters |
| 20,000 | On | 1 | Original 20,000 characters |
| 20,001 | On | 1 | 159-character notice |
| 20,001 | Off | 1 | Original 20,001 characters |

Which two rows isolate the effect of the hook? Which pair tests the exact limit?

<details>
<summary>Check your answer</summary>

The lookup ran once in every trial. Compare the last two rows to hold length constant. The hook changed what went into the next request. Compare rows two and three to hold the hook constant and add one character.

The distinction matters for a tool that issues refunds. Withholding its receipt would leave the refund itself untouched. If a refund needs approval, check permission before calling the tool.

</details>

What if a hook appears enabled but never runs? [Diagnose a skipped prompt
hook](../hook-dispatch) in two synthetic Codex profiles. This time the
checker should block a test prompt before it reaches the model stand-in.

## Check the eight recorded cases

From this directory with Python 3.10 or later, run the following offline.

```sh
python3 check.py
python3 -m unittest -q
```

The [saved results](recorded.json) contain counts and observations. The checker requires one of each condition, including both controls. Try changing a tool count to zero in a copy and pass its path to `python3 check.py copy.json`. The checker should reject that claim. Only the optional replay below exercises the framework.

## Reproduce the requests

This is an independent Hermes Labs exercise using the [proposed Agno example](https://github.com/agno-agi/agno/pull/10766). Hermes Labs maintains [Little Canary](https://github.com/hermes-labs-ai/little-canary). The proposal specifies 0.4.0. Here we test its unchanged hook with 0.5.2. The example is separate from the Agno distribution.

Use Python 3.12 in a clean environment. Setup downloads packages and [the source file](https://github.com/agno-agi/agno/blob/6da90d81128c7b1053554c4c42dd686e87c001e6/cookbook/02_agents/08_guardrails/little_canary_tool_results.py). Inspect the source before running. The replay checks its SHA-256 before loading the hook. The interactive demo stays off.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install agno==3.3.4 little-canary==0.5.2 openai==3.72.0 httpx==0.29.0
curl -fLsS https://raw.githubusercontent.com/agno-agi/agno/6da90d81128c7b1053554c4c42dd686e87c001e6/cookbook/02_agents/08_guardrails/little_canary_tool_results.py -o example.py
.venv/bin/python -I reproduce.py
.venv/bin/python check.py observed.json
```

[The replay](reproduce.py) uses an in-memory HTTP transport and a fixture key. It inspects the serialized second request, checks the call ID and exact output, and looks for the ticket marker anywhere in that request. No API key is needed. The observation stops at the simulated provider. It says nothing about a model’s answer, other log destinations, or handling of structured or streamed tool results. This exercise measures a text length rule only.
