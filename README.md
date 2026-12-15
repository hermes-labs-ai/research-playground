# Hermes Labs Research Replay Labs

Six short Python notebooks for teaching and research discussions about evidence in AI systems. Run the cells in order, then try the exercises that change one assumption or piece of evidence.

**Classroom exercise · [Same score, different answers](https://github.com/hermes-labs-ai/eval-coverage-check/tree/main/examples/classroom)** Two runs both scored 50%. Can you tell which cases changed? Use the slide and answer key, then trade an edited comparison with a partner in a browser. The linked guide and checker use the [MIT license](https://github.com/hermes-labs-ai/eval-coverage-check/blob/main/LICENSE).

**Applied exercise · [Who wrote the achievement?](examples/attribution)** Replay the Xbox / GTA VI failure class with synthetic reports. Change who supplied the words and inspect which penalties survive. [Run in Colab](https://colab.research.google.com/github/hermes-labs-ai/research-replay-labs/blob/main/notebooks/canary.ipynb#scrollTo=attribution).

| Lab | What you’ll check | Open in Colab |
| --- | --- | --- |
| [Asymmetric Burden of Proof](notebooks/asymmetric.ipynb) | Count complete matched-vignette pairs from the published Gemini follow-up and inspect how each stimulus affects the summary. | [Run notebook](https://colab.research.google.com/github/hermes-labs-ai/research-replay-labs/blob/main/notebooks/asymmetric.ipynb) |
| [Epistemic Failure Modes](notebooks/taxonomy.ipynb) | Compare counts of experiments and interactions in the paper’s selected appendix. | [Run notebook](https://colab.research.google.com/github/hermes-labs-ai/research-replay-labs/blob/main/notebooks/taxonomy.ipynb) |
| [The Generative Horizon](notebooks/horizon.ipynb) | Trace which evidence qualifiers survive a summary and how a correction supersedes an earlier claim. | [Run notebook](https://colab.research.google.com/github/hermes-labs-ai/research-replay-labs/blob/main/notebooks/horizon.ipynb) |
| [Precise Records, Unstable Meanings](notebooks/telemetry.ipynb) | Why does capping 3.66% of the gaps cut their summed duration by 83.68%? Change the cap on TraceLab data, then [trade a missing-score puzzle](https://colab.research.google.com/github/hermes-labs-ai/research-replay-labs/blob/main/notebooks/telemetry.ipynb#scrollTo=coverage-exchange) and audit detector counts. | [Run notebook](https://colab.research.google.com/github/hermes-labs-ai/research-replay-labs/blob/main/notebooks/telemetry.ipynb) |
| [Tool Differentia](notebooks/differentia.ipynb) | Choose the print tool, then [test an omitted pickup branch against a null value](https://colab.research.google.com/github/hermes-labs-ai/research-replay-labs/blob/main/notebooks/differentia.ipynb#scrollTo=branch-key). | [Run notebook](https://colab.research.google.com/github/hermes-labs-ai/research-replay-labs/blob/main/notebooks/differentia.ipynb) |
| [Behavioral Canarying](notebooks/canary.ipynb) | Compare allowed routes and completed checks, then [size a ticket queue after a retry](https://colab.research.google.com/github/hermes-labs-ai/research-replay-labs/blob/main/notebooks/canary.ipynb#scrollTo=ticket-review). | [Run notebook](https://colab.research.google.com/github/hermes-labs-ai/research-replay-labs/blob/main/notebooks/canary.ipynb) |

**[Who waits on Friday?](examples/review-queue)** Change the review schedule in a browser and find out why 25 weekly slots can leave 15 of 20 support tickets waiting.

Use **Runtime → Run all** in Colab. To work offline, clone or download this repository, open a notebook in Jupyter with Python 3.10 or later, and run the cells from top to bottom. The default activities use the Python standard library. Tool Differentia includes an optional comparison that uses LintLang 0.3.8.

The Asymmetric Burden of Proof and Epistemic Failure Modes labs use selected published summaries. Precise Records also uses five aggregate rows we derived from the public [TraceLab dataset](https://tracelab.cs.washington.edu/) (SyFI Lab, University of Washington, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). [Reproduce the timing table with DuckDB](queries/telemetry-gaps.sql). The Generative Horizon, Tool Differentia and Behavioral Canarying use teaching examples. Each notebook identifies its source paper, the evidence used in the exercise, and the limits of the result. Find the full papers and original reproducibility materials in the [Hermes Labs research index](https://hermes-labs.ai/research).

## Attribution and reuse

Hermes Labs publishes the original teaching material under [CC BY 4.0](LICENSE). The source papers are by Rolando Bosch, Hermes Labs. Each notebook names its paper’s version DOI and identifies any adapted material. Linked materials retain the licenses specified by their maintainers.
