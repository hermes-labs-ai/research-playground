# Why do three invalid responses cost only two pairs?

Replay 80 recorded Gemini responses through EleutherAI’s LM Evaluation Harness
(`lm-eval`). The September 2026 follow-up asked how much probability each model
assigned to the conclusion of a synthetic study, comparing evidence of a positive
effect (A) with matched evidence of absence (B). This exercise uses the recorded
answers. It makes no model calls and produces no new evidence.

## Set up once online

From this directory, use Python 3.12 and a fresh temporary directory outside the
checkout. The example reads four files from the
[pinned replication](https://github.com/hermes-labs-ai/the-asymmetric-burden-of-proof/tree/1ca1a3dbd7c78b3780b5f92af7690581f10e3551/replications/2026-09-02-gemini-current-model).
It checks their SHA-256 digests before executing the unchanged analyzer in memory.

```sh
work=$(mktemp -d)
python3.12 -m venv "$work/env"
. "$work/env/bin/activate"
python -m pip install 'lm-eval==0.4.13'
export REPLICATION="$work/replication"
base=https://raw.githubusercontent.com/hermes-labs-ai/the-asymmetric-burden-of-proof/1ca1a3dbd7c78b3780b5f92af7690581f10e3551/replications/2026-09-02-gemini-current-model
for file in data/prompts.json raw/responses.jsonl src/analyze.py results/analysis.json
do
  curl -fsSL --create-dirs "$base/$file" -o "$REPLICATION/$file"
done
```

## Replay offline

In the same shell, disconnect if you like. No account or API key is needed.

```sh
export HF_HUB_OFFLINE=1 HF_DATASETS_OFFLINE=1
python replay.py "$REPLICATION"
python -m unittest -v
```

| Recorded model | Valid responses | Complete A/B units | Mean gap (pp) | Pair-cluster 95% interval (pp) | Verdict |
| --- | ---: | ---: | ---: | ---: | --- |
| Gemini 3.1 Flash-Lite | 40/40 | 20/20 | +16.5 | [−4.5, +37.5] | Inconclusive |
| Gemini 3.1 Pro Preview | 37/40 | 18/20 | −9.667 | [−51.929, +9.05] | Inconclusive |

Look at `schema_failures` in `results/analysis.json`. The original analyzer rejected
three responses, all for Pro Preview’s Mineral Compound 44-B vignette. One
contains a complete JSON object inside an unclosed Markdown fence. This replay
preserves the analyzer’s exclusions. Two rejected responses share a run number,
so they exclude the same pair. That leaves **77/80 valid responses and 38/40
complete pairs**. Neither model’s interval excludes zero. Four vignettes and two
recorded model aliases cannot establish a general model property or trend.

## What the harness checks

Each prompt appears ten times across models and runs. A local `generate_until`
backend looks up answers by model, vignette, condition and run, then checks the
exact prompt. The task sends all five runs separately to the original analyzer.
It subtracts B’s probability of approximately zero effect from A’s probability
of a positive effect, in percentage points, for each complete unit. It averages
those gaps without imputing missing values.

The [preregistered analysis](https://github.com/hermes-labs-ai/the-asymmetric-burden-of-proof/blob/1ca1a3dbd7c78b3780b5f92af7690581f10e3551/replications/2026-09-02-gemini-current-model/PREREGISTRATION.md)
resamples the four vignettes with replacement 10,000 times (seed 20260902).
All complete runs for each sampled vignette travel together. Harness row-level
bootstrapping is disabled. The replay checks every per-model field against the
published analysis, including schema failures and uncertainty.

This local [harness task](https://github.com/EleutherAI/lm-evaluation-harness/blob/main/docs/new_task_guide.md)
uses the Python API with an in-memory backend. It requires neither a globally
registered [plugin](https://github.com/EleutherAI/lm-evaluation-harness/blob/main/docs/plugins.md)
nor a fork. It can replay only the two recorded models.

Rolando Bosch (2026), [*The Asymmetric Burden of Proof: LLMs Show a Null-Result
Asymmetry in a Matched-Vignette Benchmark*](https://doi.org/10.5281/zenodo.18867694),
Hermes Labs, working paper. The paper and original package materials carry
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
See the [source license](https://github.com/hermes-labs-ai/the-asymmetric-burden-of-proof/blob/1ca1a3dbd7c78b3780b5f92af7690581f10e3551/LICENSE.md).
The adapter leaves the source files and third-party outputs external and unchanged.
