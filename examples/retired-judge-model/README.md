# What does Ragas report when its default judge is retired?

Ragas scores answers by asking a judge model. If you call `evaluate()` without naming one, version 0.4.4 asks for `gpt-4o-mini`. OpenAI's [deprecations page](https://developers.openai.com/api/docs/deprecations) lists `gpt-4o-mini` and `gpt-4o-mini-2024-07-18` for shutdown on January 14, 2027. Will your evaluation stop with an error, or finish without a score? See it now with a local stand-in that refuses the model.

## Run it

Use git and Python 3.9, 3.10, 3.11, 3.12, 3.13 or 3.14. No account or API key is needed. On 27 December 2026 the replay reproduced the result on each of those six versions, on macOS (arm64). Other systems were not tried.

```sh
git clone https://github.com/hermes-labs-ai/research-playground
cd research-playground/examples/retired-judge-model
python3 replay.py
```

The script installs Ragas from PyPI in a temporary environment. Expect about one minute and 650 MB of temporary disk, removed when it finishes. The output looks like this, with the file path and the 404 messages shortened.

```text
ragas 0.4.4  (openai 3.76.1, instructor 1.18.0)
  file:   .../ragas/evaluation.py
  sha256: 79fdbacf1229e5cf1d0d17963ce00b7dd90f6f7e4692a683bc7b3845e2dd88f4

Every model answers
  evaluate(), no judge given:       returned [1.0, 1.0]
  model it asked for:               gpt-4o-mini
  metric called directly:           returned [1.0]
  @experiment:                      returned [1.0, 1.0]

gpt-4o-mini is refused with a 404
  evaluate(), no judge given:       returned [nan, nan], error log lines: 2 from ragas, 4 from instructor
  evaluate(raise_exceptions=True):  raised InstructorRetryException: Error code: 404 ...
  metric called directly:           raised InstructorRetryException: Error code: 404 ...
  @experiment:                      returned [], 2 printed warnings, error log lines: 4 from instructor
  evaluate(), gpt-6-luna given:     returned [1.0, 1.0]

REPRODUCED: with its default judge refused, evaluate() in 0.4.4 returns nan for every row, and @experiment returns no rows.
```

## Read the result

- **Every model answers.** A check that the setup works. The same two rows get a real score when the judge replies.
- **`evaluate()`, no judge given.** It returns normally and each row is `nan`. For each failed row, Ragas logs one error. In the versions shown above, `instructor`, the library it uses to call the judge, logs two more. Older `instructor` releases, such as 1.15.1, log none. By default these errors appear in the console, but the return value carries only the `nan`. The [`evaluate()` reference](https://docs.ragas.io/en/latest/references/evaluate/) describes the `nan`: a failed row becomes `np.nan` unless you pass `raise_exceptions=True`.
- **Metric called directly.** `Faithfulness` from `ragas.metrics.collections`, the current metrics. It has no default judge, so the replay names `gpt-4o-mini`, as many Ragas examples do. The error reaches you.
- **`@experiment`.** The replacement Ragas recommends for the deprecated `evaluate()`, running that same metric. A row that fails is left out of the result. Ragas prints one warning for it. In the versions shown above, `instructor` also logs two errors.
- **File and sha256.** The installed code that picks the default. Compare it with the source at [`v0.4.4`, line 179](https://github.com/vibrantlabsai/ragas/blob/v0.4.4/src/ragas/evaluation.py#L179).

The exit code is 0 for this result, 1 for any other result and 2 if the replay could not run. Try `python3 replay.py --retired gpt-4o` to see it fail: the default judge is still answering. Add `--version VERSION` to test another release or `--workdir DIR` to keep the environment. `python3 -m unittest` checks the verdict logic offline.

## Protect your own evaluation

Name the judge, so that the choice is yours and not a default. `gpt-6-luna` is the replacement OpenAI lists. A different judge can score differently, so compare the two on the same rows while the old one still answers.

```python
from openai import OpenAI
from ragas.llms import llm_factory

judge = llm_factory("gpt-6-luna", client=OpenAI(), max_tokens=4096)
result = evaluate(dataset, metrics=metrics, llm=judge)
```

Ragas's source suggests 4096 or more for GPT-5 and o-series models. A reply cut off at the default 1,024 also becomes `nan`. This was not run against OpenAI.

`evaluate()` takes metrics from `ragas.metrics`. For `ragas.metrics.collections`, pass the judge to the metric, as in `Faithfulness(llm=judge)`, with an `AsyncOpenAI` client.

To stop on a failure instead, pass `raise_exceptions=True` to `evaluate()`.

Otherwise, count missing scores before you report an average. A check such as `score < 0.8` does not catch `nan`, because that comparison is false. When only some rows fail, the average Ragas prints covers the remaining rows, as discussed in Ragas [issue #3028](https://github.com/vibrantlabsai/ragas/issues/3028).

```python
import math

scores = [row["faithfulness"] for row in result.scores]
missing = sum(math.isnan(score) for score in scores)
if missing:
    raise SystemExit(f"{missing} of {len(scores)} rows have no score")
```

With `@experiment`, compare the number of rows instead.

```python
results = await my_experiment.arun(dataset)
if len(results) != len(dataset):
    raise SystemExit(f"{len(dataset) - len(results)} of {len(dataset)} rows are missing")
```

## What this shows

The stand-in is a small server on your own computer. It imitates two replies from the OpenAI chat completions API: a fixed answer that supports every statement, and a 404 with the code `model_not_found`, which OpenAI's [error guide](https://developers.openai.com/api/docs/guides/error-codes) describes. The replay was not run against OpenAI. The exact reply after the shutdown is not known yet, and nothing here shows how `gpt-6-luna` scores.

This affects you only if you rely on the default or name a retired model yourself. Naming another judge avoids it. The replay covers one metric, `Faithfulness`, in one release. It does not cover other providers or test set generation, which also has a `gpt-4o-mini` default.
