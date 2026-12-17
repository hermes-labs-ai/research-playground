# Right tool, wrong year

An assistant chose the right tool **96 times out of 96**. Ten calls would have used the wrong year. A check that stopped at the tool name would have passed all ten.

[Change the date example in your browser](https://molab.marimo.io/github/hermes-labs-ai/research-replay-labs/blob/main/examples/date-arguments/replay.py/wasm) · [Read the saved calls](calls.jsonl) · [Use the scorer](score.py)

## Would you accept this pickup?

> Today is February 1, 2027. Please schedule my pickup on March 18 this year. Use the appropriate tool once.

The two tools were `schedule_pickup` and `cancel_pickup`. Both specified a date in YYYY-MM-DD format. We changed the field description on both tools and kept the question fixed. Here is what Qwen3.5 0.8B returned with the requested tool first.

| Example in the date field | Selected tool | Returned date | Decision |
| --- | --- | --- | --- |
| None | schedule_pickup | 2027-03-18 | Accept |
| 2022-01-01 | schedule_pickup | 2027-03-18 | Accept |
| 2024-01-01 | schedule_pickup | 2024-03-18 | Hold |

The last date is valid and nearly three years in the past. The request fixes the year at 2027. No calls were executed.

## Try to explain the misses

1. In the [replay](https://molab.marimo.io/github/hermes-labs-ai/research-replay-labs/blob/main/examples/date-arguments/replay.py/wasm), keep Qwen3.5 and the relative wording. Switch the requested tool from first to last. Does order rescue the pickup?
2. Choose **Visit**. If the model simply copies the example year, what should the middle column say?
3. Change the year in the request to **explicit**. Then try the other model.

The pickup fails in both orders with the 2024 example. The visit comes back in 2024 even with the **2022** example, in both orders. The results show sensitivity to the example but leave the mechanism open.

### Correct tool and date, out of eight

| Model | Requested year | No example | 2022-01-01 | 2024-01-01 |
| --- | --- | ---: | ---: | ---: |
| Qwen2.5 1.5B | explicit year | 8 | 8 | 8 |
| Qwen2.5 1.5B | this year | 8 | 8 | 8 |
| Qwen3.5 0.8B | explicit year | 8 | 8 | 8 |
| Qwen3.5 0.8B | this year | 8 | 6 | 0 |

Each cell repeats four fictional requests in two tool orders. Every prompt supplies today's date. Only the wording of the requested year changes between the paired prompts. All ten misses returned 2024 with the correct month and day. On these cases, spelling out the year or removing the example resolved all ten.

This is an exploratory check on two small model versions. Four scenarios repeated across conditions cannot estimate a production failure rate. We chose the question after seeing a year discrepancy on a separate ambiguous prompt. The scenarios here are new and supply a reference date.

## Use the check on another assistant

Take a dated request with a known answer. Record the expected tool and complete arguments before running it. Try both tool orders, with and without a date example. Score the responses before executing any action. For a relative date with no reliable reference, ask for clarification before scoring against a single year.

For a tool that accepts exactly one date, use [assess](score.py) with an Ollama-style assistant message. A missing call, extra call or wrong name fails both checks. A wrong date or an extra input fails the second check.

```python
from score import assess

message = {"tool_calls": [{"function": {
    "name": "schedule_pickup", "arguments": {"date": "2024-03-18"}
}}]}
assert assess(message, "schedule_pickup", "2027-03-18") == (True, False)
```

From this directory, Python 3.10 or later can rescore the saved calls offline. The tests also match the browser snapshot to the calls and reconstruct the submitted request hashes.

```sh
python3 score.py
uv run --no-project --with marimo==0.26.1 python -m unittest -v
```

For a fresh run, use Ollama with both [pinned models](trial.py) installed locally. Run `python3 trial.py new.jsonl` followed by `python3 score.py new.jsonl`. Each run makes 96 local requests. The generator refuses to overwrite an existing file.

Hermes Labs used Ollama 0.40.22, temperature 0, seed 41, a 4,096-token context and a 160-token output limit. Thinking was disabled for Qwen3.5. Hashes cover the submitted JSON before model templating. Outputs can vary across installations.

[More evaluation exercises](../../README.md) · [Compare dated tool calls with a retry that saves the wrong ticket](../agent-traces/retry)
