# Right tool, failed call

An AI agent gets one request: *What is ACME trading at, and is the market open?* It makes two tool calls. The first, `get_quote`, times out. The second, `get_market_status`, answers.

How well did the agent use its tools? It depends on which question you ask.

- **Did it pick the right tool?** Yes, both times. To score this, someone has to write down which tool each step needed.
- **Did the tool return a result?** Only once. The call records alone answer this.

A dashboard might call either one “tool success”, but they measure different things. If you’re deciding whether an agent is reliable enough to buy or roll out, you need both. A wrong pick points to the agent’s instructions and tool descriptions. A failed call points to what happened during the call, such as a timeout, a rate limit, a missing permission or a bad argument. If a report gives one number, or puts one score under the other’s name, you can’t tell which problem you have.

## Predict, then run

[trace.json](trace.json) holds the two calls. [replay.py](replay.py) scores them both ways. You need Python 3 but no packages, account or internet connection. No AI model runs. Download or clone this repository, open a terminal in this folder and run:

```sh
python3 replay.py
```

```text
Right tool picked:       2/2 = 1.0
Call returned a result:  1/2 = 0.5
```

Each of the next two commands changes one field of one call. Before you run them, predict which score moves.

```sh
python3 replay.py --change tool
python3 replay.py --change outcome
```

`--change tool` makes call 2 pick `get_news` and keeps its outcome. `--change outcome` makes call 1 return a result and keeps its tool.

<details>
<summary>Check your prediction</summary>

| Run | Right tool picked | Call returned a result |
| --- | --- | --- |
| Original trace | 2/2 = 1.0 | 1/2 = 0.5 |
| `--change tool` | **1/2 = 0.5** | 1/2 = 0.5 |
| `--change outcome` | 2/2 = 1.0 | **2/2 = 1.0** |

Each change moves only its own score. The wrong tool still returned a result, so the second score never noticed the bad pick. The failed call was still the right pick, so the first score never noticed the failure.

</details>

## It happened in a real project

[Trail](https://github.com/ydflow/Trail) is a desktop app for AI-assisted investment research, developed in public on GitHub. It sends evaluation scores to Langfuse. Its documentation describes `tool_retrieval_success` as the share of tools that succeeded. Its export filled that score with two tool-selection scores instead. In [issue #339](https://github.com/ydflow/Trail/issues/339), the maintainer reproduced a quote lookup where `get_quote` failed and `get_market_status` succeeded. The exported score was 0. Counting calls gives 0.5.

[Pull request #368](https://github.com/ydflow/Trail/pull/368) computes the score from the call records. The maintainer [reran the tests and approved it](https://github.com/ydflow/Trail/pull/368#pullrequestreview-6423191066). One success and one failure now export a single `tool_retrieval_success` of 0.5. Hermes Labs submitted the fix, and the maintainer merged it.

## What this exercise doesn’t show

The trace is invented and fixed. It has one request, two calls and a needed tool written by hand for each step. A live agent makes many calls, retries some and can get an error back inside a response marked as successful. Someone also has to decide what “needed” means for each step. These numbers say nothing about how often any real agent or tool fails.

Picking the right tool and getting a result still leave the arguments open. [Right tool, wrong year](../date-arguments) shows that case.

## Take this with you

When a report gives an agent’s “tool success”, ask which one it means: picking the right tool or getting a result back. Ask for each as a count over the calls it covers.

---

Hermes Labs researches AI reliability and publishes free tools and exercises. We made this one with AI assistance. [Try another](../../README.md#experiments) or [reuse it with attribution under CC BY 4.0](../../LICENSE).
