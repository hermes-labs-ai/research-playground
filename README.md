<a name="hermes-labs-research-replay-labs"></a>

# Hermes Labs Research Playground

Can two runs get the same score and fail on different cases? [Try the experiment in Research Playground](https://hermes-labs.ai/research/playground). Change which answers are correct in a synthetic evaluation and compare the runs case by case.

For a class or reading group, [open the six Python notebooks](#teaching-materials). Each pairs a paper with an exercise you can adapt. For a five-minute exercise on checking AI work, [try **Would you sign off?** offline or import it into a SCORM 1.2 course](examples/sign-off). To check merged upstream work, [rerun three fixes](#run-it-yourself).

<a name="try-one-question-in-your-browser"></a>

On Hugging Face, [check coverage for three cases][coverage], [find a schema error][schema] or [compare two tool descriptions][tools].

[Try three SQL experiments](queries) in your browser. Change a time limit, find four regressions or join two site reports.

## Experiments

Use the built-in examples. You can run them without an account or an API key.

| Question | Try it | Check your reasoning |
| --- | --- | --- |
| Can three retrieval runs score 0.50 for different reasons? | [Compare five fictional search runs](examples/retrieval-coverage) offline in Python. | Check which topics have usable results and which topics count toward the average. |
| Can a pilot improve from 66% to 79% while both request types miss more often? | [Compare the same mix of requests](examples/pilot-mix) in a fictional help desk. | How much of the change survives when you hold the workload mix fixed? |
| Can a release fail even when the comparison finds no regressions? | [Replay one missing verdict](https://github.com/hermes-labs-ai/hermes-jailbench/blob/main/docs/synthetic-release-decision.md) · [简体中文](https://github.com/hermes-labs-ai/hermes-jailbench/blob/main/docs/synthetic-release-decision.zh-CN.md). Start on paper with 45 cases. | One partner compares the failing report with a complete baseline. The other uses the incomplete baseline. Which verdict can only one partner compare? |
| Can a passing experiment leave a score out? | [Check a Langfuse Action report](examples/score-coverage) offline using Python. | Replace a missing score with zero. Does the average change? |
| Why did a search for December 16 return December 15? | [Change the search rule](examples/branch-hours) for one library question. | Does removing clock times fix the ranking, or leave a tie? |
| Why does a local catalog schema fail to validate a catalog? | [Run the DCAT-US validator](examples/dcat-us-catalog) with all the definitions and then with only the root schema. | Which result means the input failed, and which means the check could not run? |
| Did a connected assistant use the tool? | [Compare two identical answers](examples/mcp-call) and run the offline check. | Can you match a return to the right call in the same session? |
| Can an enabled prompt hook silently skip a check? | [Compare two synthetic hook profiles](examples/hook-dispatch) offline. | Count checker calls and see which prompt reached the model stand-in. |
| Did the ticket lookup run if the next request contains only a notice? | [Compare eight Agno runs](examples/tool-return) with a synthetic support ticket. | Check the tool call count, then switch off the result hook and compare the same 20,001 characters. |
| Can the same response give you both `"3"` and `3`? | [Replay a shipping quote](examples/numeric-arguments) with one fixed response and two tool definitions. | Check which fields change type and why the postal code keeps its leading zero. [Try a saved call](examples/numeric-arguments#check-your-own-tool-locally) offline. |
| Is the limit you wrote on a tool argument in the tool's schema, and is a bad value stopped? | [Give one limit to nine tool libraries](examples/tool-limits) and call the tools with 999. | Compare the rule in each schema with what reaches the function. [Check your own tool](examples/tool-limits#check-your-own-tool) offline. |
| Can the right array shape hide a wrong assignment? | [Compare the written cells across three array libraries](examples/indexed-assignment). | Count the mismatched cells when the two indexed axes are the same size. |
| Can two successful predictions estimate different quantities? | [Compare a fitted Poisson count with its unit-rate prediction](examples/poisson-prediction). | Reset the fitted offset and exposure separately. Which input explains each change? |
| Can an equation have generated speech and still lack an accessible name? | [Inspect MathJax output in Chromium](examples/mathjax-accessibility). | Compare DOM speech, the accessibility tree and page errors for the same equation. |
| Can the same trim recipe change a label after migration? | [Replay a synthetic CSV in OpenRefine and OxRefine](examples/refine-recipe-compatibility). | Which boundary spaces survive, and which explicit rule makes the outputs agree? |
| Can a four-row export still total $1,000 after losing an invoice? | [Reconcile the invoice IDs and amounts](examples/invoice-reconciliation) offline with Python. | Which records would you require the migration to repair before you sign off? |
| Can every tool choice be correct and ten dates still be wrong? | [Replay 96 calls in marimo](https://molab.marimo.io/github/hermes-labs-ai/research-playground/blob/main/examples/date-arguments/replay.py/wasm). | [Check the year](examples/date-arguments) before accepting a booking. Try a different example in the date field. |
| Did the agent pick the wrong tool, or did the tool fail? | [Score two tool calls two ways](examples/tool-outcome) offline with Python. No AI model runs. | Change only the selected tool, then only the call outcome. Which score moves each time? |
| Would you ship a jump from 15 to 44 correct answers out of 48? | [Compare two row orders in marimo](https://molab.marimo.io/github/hermes-labs-ai/research-playground/blob/main/examples/donor-updates/replay.py/wasm). | [Find the cases that got worse](examples/donor-updates) and decide when to withhold a donor update. |
| Can three wrong answers pass a coverage check? | [Run the three cases][coverage], then choose **Score all three as wrong**. | Coverage is complete even at 0% accuracy. Which two cases lacked scores before the change? [Teach the ten-minute comparison](https://github.com/hermes-labs-ai/eval-coverage-check/tree/main/examples/classroom) with a slide and answer key ([MIT](https://github.com/hermes-labs-ai/eval-coverage-check/blob/main/LICENSE)). |
| Two sites passed each time. Was it the same pair? | [Compare the file and page checks](examples/page-evidence) on four simulated agent websites. | How many pages actually received a verdict? |
| Did the second task take zero seconds? | [Compare two workflow exports](examples/workflow-runtimes/README.md) and run the local check. | Both totals match. Which original actually records two runtimes? |
| Which follow-up did both CRM queues get wrong? | [Compare five requests in n8n](examples/crm-queues) with no external calls. | Change one reply flag without changing either queue. Which error disappears? |
| Two jobs reported success. Which one has a missing record? | [Compare the schedule with two exports](examples/scheduled-jobs) or [check a planned switch between schedulers](examples/scheduled-jobs#before-switching-schedulers) offline. | Advance the coverage time by five minutes without adding a record. Which answer changes? |
| Did an agent move a support ticket? | [Change one receipt in marimo](https://molab.marimo.io/github/hermes-labs-ai/research-playground/blob/main/examples/agent-traces/receipt.py/wasm) or [compare two exports with a partner](examples/agent-traces). | Add the final decision and two service receipts. Which record establishes that this request completed the move? [Replay a timed-out write in Inspect AI](examples/agent-traces/retry) to see how the same calls can save different tickets. |
| Three runs report `paid`. Which refund matches the approval? | [Read the ledgers](examples/agent-traces/retry/refund) or replay the crashes offline in Python. | Would a check for duplicate refunds catch both errors? |
| What gets skipped when a handoff note says “Done”? | [Replay one handoff with two notes](examples/handoff-note) offline with Python. No AI model runs. | Which line in the second note sends the untested link back for a check? |
| Did the model ignore the instruction, or never receive it? | [Trim one chat history in two Semantic Kernel releases](examples/system-prompt-truncation) with one command. No AI model runs. | Compare the first role after trimming in 1.41.0 and 1.41.1. Which release would you check before rewriting the prompt? |
| Can 25 review slots leave 15 of 20 tickets waiting? | [Change the shift in marimo](https://molab.marimo.io/github/hermes-labs-ai/research-playground/blob/main/examples/review-queue/review_queue.py/wasm). Move Friday’s share from 100% to 80%. | The backlog falls to 11. Explain where the other four reviews fit, then [try your own week](examples/review-queue). |
| How much can one vignette move an estimate? | [Replay the Gemini results](https://huggingface.co/spaces/hermes-labs-ai/gemini-null-result-replay). Omit Compound QX-7. | Flash-Lite’s mean gap rises from 16.5 to 20 percentage points. This is an exploratory comparison. [Count the complete pairs](notebooks/asymmetric.ipynb) before interpreting the result. [Replay the paired analysis in lm-eval](examples/gemini-lm-eval). |
| Would you know which tool to call? | [Run the LintLang scan][tools], load the example fix and scan again. | Identify the new selection criteria. [Try the library example](notebooks/differentia.ipynb) and explain why a clean scan alone cannot establish which tool a model will choose. |
| Can a strict schema accept arbitrary keys? | [Select Dictionary][schema] and find the flagged field. | How would a list of key-value pairs change the data? Compare the [tool definitions and examples](https://huggingface.co/collections/hermes-labs-ai/hermes-labs-guide-to-ai-tool-definitions-6b1f2cfa643bcbb82658421e). |
| Can valid YAML fail an Agent Skills check? | [Replay two frontmatter checks on the GitSkills sample](examples/skill-frontmatter). | Which denominator answers your question? Compare all parse-valid contents with those that declare each optional field. |

For more practice, [explore the evaluation datasets and replays](https://huggingface.co/collections/hermes-labs-ai/what-did-the-ai-evaluation-miss-6b1edd031c25be268675c641).

### When the check passes and the answer is wrong

Each replay runs a published release on your computer, except the pip-audit one, which recounts saved data. No account, API key or AI model is used. Where a release fixed the problem, the upstream project made the fix. Hermes Labs wrote the replays.

| Question | Try it | Check your reasoning |
| --- | --- | --- |
| Can an evaluation mark 1234599 correct when the answer is 1234567? | [Score six answers in two Inspect AI releases](examples/numeric-match) with one command. | Which wrong answers change to incorrect in 0.3.298, and which decimal still passes? |
| Can a valid object hold the draft instead of the final answer? | [Parse five fixed replies in two LangChain releases](examples/last-text-block) with one command. | Which reply changes from approved to not approved, and which should be discarded? |
| Did the reply finish, or did the stream stop early? | [Cut off one LangChain stream](examples/unfinished-stream) with one command. | What changes when you require a finish signal, and which servers would then always fail? |
| What does Ragas report when its default judge model is shut down? | [Refuse the default judge in Ragas 0.4.4](examples/retired-judge-model) with one command. | Which scores are missing, and does `score < 0.8` notice? [Protect your own evaluation](examples/retired-judge-model#protect-your-own-evaluation). |
| Does your similarity cutoff keep the nearest documents or the farthest? | [Check saved scores from any search library](examples/score-direction) offline, or rerun eight LlamaIndex store setups. | Which stores drop the nearest document at 0.7, and why is plain top-k unaffected? |
| Did your CSV loader put every value under the right column name? | [Load small CSV files with three AI libraries](examples/shifted-columns) with one command, or check your own file. | Why does one comma in row 1 shift the undamaged rows, and when does `index_col=False` lose text? |
| Does your approval rule still name a real tool after you add an MCP server? | [Add a second server to a LangChain agent](examples/approval-names) with one command, or check your own names offline. | Which rule stops asking, and why does a call cap of 1 then allow 4 deletes? |
| What can `No known vulnerabilities found` miss? | [Compare pip-audit's two services](examples/audit-gap) on your own pinned packages, or recount our saved answers offline. | For how many of 88 packages did only one service list anything? |

<a name="run-it-yourself"></a>

## Check three upstream fixes yourself

Hermes Labs wrote these three fixes, and maintainers of each project merged them. Each has a replay
that installs the published releases from before and after the fix and compares what they do. You need
git, Python and an internet connection. No account, API key or AI model is used.

| What broke | Report, merge and release | Run | What it does not prove |
| --- | --- | --- | --- |
| **Semantic Kernel for Python.** Trimming a long chat removed the system message, so the next request went out without its instructions. | A user reported it in [issue #12612](https://github.com/microsoft/semantic-kernel/issues/12612). Hermes Labs wrote the fix and a Microsoft maintainer merged it in [PR #13610](https://github.com/microsoft/semantic-kernel/pull/13610) on 2026-03-19. First released in 1.41.1. | [`examples/system-prompt-truncation`](examples/system-prompt-truncation)<br>`python3 replay.py`<br>Python 3.10 to 3.13, about one minute. | It trims one synthetic history with the truncation reducer. It shows what a model would be sent, not what a model does. It does not run the summarization reducer. |
| **LangChain with Claude.** With extended thinking on, Anthropic rejects a forced tool choice. In `langchain-anthropic` 1.3.4, `bind_tools` sent both together and gave no warning. | A user reported it and named the cause in [issue #35539](https://github.com/langchain-ai/langchain/issues/35539). Hermes Labs wrote the fix and a LangChain maintainer merged it in [PR #35544](https://github.com/langchain-ai/langchain/pull/35544) on 2026-03-05. First released in 1.3.5. | [`examples/forced-tool-choice`](examples/forced-tool-choice)<br>`python3 replay.py`<br>Python 3.10 to 3.14, about half a minute. | It records the request on your computer. It does not show Anthropic's rejection, which is known from the issue and from Anthropic's documentation. With the fix, a tool call is no longer guaranteed. |
| **DSPy.** An empty evaluation set stopped with `ZeroDivisionError: division by zero`, raised from a logging line that did not name the cause. | A comment on the closed [PR #1193](https://github.com/stanfordnlp/dspy/pull/1193) suggested a clearer error. Hermes Labs wrote the fix and a DSPy maintainer merged it in [PR #9978](https://github.com/stanfordnlp/dspy/pull/9978) on 2026-08-26. First stable release with it: 3.4.0. | [`examples/empty-evaluation-set`](examples/empty-evaluation-set)<br>`python3 replay.py`<br>Python 3.10 to 3.14, about one minute. | This is a small fix. Both releases stop on an empty set. The error changes from `ZeroDivisionError` to a `ValueError` that names the empty set, and no wrong score was reported before it. |

Clone this repository and run each command inside the folder named in the table. The folder's README
gives the full steps, the expected output and the file hashes to compare with the upstream release tags.

Exit code 0 means the published difference was reproduced. 1 means it was not. 2 means the comparison
could not run.

We chose these three because each can be checked by installing two published releases. They are not a sample of all our work. A merge
means the maintainers accepted that change. It is not an endorsement of Hermes Labs. We wrote the
replays and have run them only on macOS.

[coverage]: https://huggingface.co/spaces/hermes-labs-ai/eval-coverage-check
[schema]: https://huggingface.co/spaces/hermes-labs-ai/strict-schema-check
[tools]: https://huggingface.co/spaces/hermes-labs-ai/lintlang-playground

<a name="explore-the-notebooks"></a>

## Teaching materials

**Can different inputs print the same result?** [Check all six notebooks offline](replay) with `python3 replay/check.py` from the repository root. Then compare two timing edits. One changes the input without changing a single printed number.

**Applied exercise · [Who wrote the achievement?](examples/attribution)** Replay the Xbox / GTA VI failure class with synthetic reports. Change who supplied the words and inspect which penalties survive. [Run in Colab](https://colab.research.google.com/github/hermes-labs-ai/research-playground/blob/main/notebooks/canary.ipynb#scrollTo=attribution).

| Lab | What you’ll check | Run online |
| --- | --- | --- |
| [Asymmetric Burden of Proof](notebooks/asymmetric.ipynb) | Count complete matched-vignette pairs from the published Gemini follow-up and inspect how each stimulus affects the summary. | [JupyterLite](https://jupyter.org/try-jupyter/lab/index.html?fromURL=https://raw.githubusercontent.com/hermes-labs-ai/research-playground/22a00128633538ecdbf8b2bd55e046de1e836013/notebooks/asymmetric.ipynb) · [Colab](https://colab.research.google.com/github/hermes-labs-ai/research-playground/blob/main/notebooks/asymmetric.ipynb) |
| [Epistemic Failure Modes](notebooks/taxonomy.ipynb) | Compare counts of experiments and interactions in the paper’s selected appendix. | [JupyterLite](https://jupyter.org/try-jupyter/lab/index.html?fromURL=https://raw.githubusercontent.com/hermes-labs-ai/research-playground/22a00128633538ecdbf8b2bd55e046de1e836013/notebooks/taxonomy.ipynb) · [Colab](https://colab.research.google.com/github/hermes-labs-ai/research-playground/blob/main/notebooks/taxonomy.ipynb) |
| [The Generative Horizon](notebooks/horizon.ipynb) | Trace what a summary drops. In the [15-minute lesson and printable worksheet](https://hermes-labs.ai/research/the-generative-horizon/lesson), decide whether two identical statements justify the same action. No code required for the worksheet. | [JupyterLite](https://jupyter.org/try-jupyter/lab/index.html?fromURL=https://raw.githubusercontent.com/hermes-labs-ai/research-playground/22a00128633538ecdbf8b2bd55e046de1e836013/notebooks/horizon.ipynb) · [Colab](https://colab.research.google.com/github/hermes-labs-ai/research-playground/blob/main/notebooks/horizon.ipynb) |
| [Precise Records, Unstable Meanings](notebooks/telemetry.ipynb) | Why does capping 3.66% of the gaps cut their summed duration by 83.68%? Change the cap on TraceLab data, then [trade a missing-score puzzle](https://colab.research.google.com/github/hermes-labs-ai/research-playground/blob/main/notebooks/telemetry.ipynb#scrollTo=coverage-exchange) and audit detector counts. | [JupyterLite](https://jupyter.org/try-jupyter/lab/index.html?fromURL=https://raw.githubusercontent.com/hermes-labs-ai/research-playground/22a00128633538ecdbf8b2bd55e046de1e836013/notebooks/telemetry.ipynb) · [Colab](https://colab.research.google.com/github/hermes-labs-ai/research-playground/blob/main/notebooks/telemetry.ipynb) |
| [Tool Differentia](notebooks/differentia.ipynb) | Choose the print tool, then [test an omitted pickup branch against a null value](https://colab.research.google.com/github/hermes-labs-ai/research-playground/blob/main/notebooks/differentia.ipynb#scrollTo=branch-key). | [JupyterLite](https://jupyter.org/try-jupyter/lab/index.html?fromURL=https://raw.githubusercontent.com/hermes-labs-ai/research-playground/22a00128633538ecdbf8b2bd55e046de1e836013/notebooks/differentia.ipynb) · [Colab](https://colab.research.google.com/github/hermes-labs-ai/research-playground/blob/main/notebooks/differentia.ipynb) |
| [Behavioral Canarying](notebooks/canary.ipynb) | Compare allowed routes and completed checks, then [size a ticket queue after a retry](https://colab.research.google.com/github/hermes-labs-ai/research-playground/blob/main/notebooks/canary.ipynb#scrollTo=ticket-review). | [JupyterLite](https://jupyter.org/try-jupyter/lab/index.html?fromURL=https://raw.githubusercontent.com/hermes-labs-ai/research-playground/22a00128633538ecdbf8b2bd55e046de1e836013/notebooks/canary.ipynb) · [Colab](https://colab.research.google.com/github/hermes-labs-ai/research-playground/blob/main/notebooks/canary.ipynb) |

**JupyterLite runs in your browser without a login.** Open one notebook, choose **Python (Pyodide)** for that file and wait for **Idle**. Select **Run → Run All Cells**. Jupyter may reopen earlier tabs. Cancel any overwrite prompt to keep your edits.

Use **Runtime → Run all** in Colab. To work offline, clone or download this repository, open a notebook in Jupyter with Python 3.10 or later, and run the cells from top to bottom. The default activities use the Python standard library.

<details>
<summary>Run the original LintLang check in JupyterLite</summary>

Open **Tool Differentia** above. To compare the teaching example with the release used in the paper, insert a code cell just before the final code cell. This downloads LintLang 0.3.8 and its dependencies into the browser kernel.

```python
import micropip
await micropip.install("lintlang==0.3.8")
```

Change `RUN_REFERENCE = False` to `RUN_REFERENCE = True` in the final cell and select **Run → Run All Cells**. Look for two H1.6 findings followed by two pairs with no finding. Both ‘print’ versus ‘ebooks’ and ‘Indigo’ versus ‘Lavender’ distinguish the words. Which pair helps you choose a tool?

</details>

The Asymmetric Burden of Proof and Epistemic Failure Modes labs use selected published summaries. Precise Records also uses five aggregate rows we derived from the public [TraceLab dataset](https://tracelab.cs.washington.edu/) (SyFI Lab, University of Washington, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). [Reproduce the timing table with DuckDB](queries/telemetry-gaps.sql). The Generative Horizon, Tool Differentia and Behavioral Canarying use teaching examples. Each notebook identifies its source paper, the evidence used in the exercise, and the limits of the result. Find the full papers and original reproducibility materials in the [Hermes Labs research index](https://hermes-labs.ai/research).

## Attribution and reuse

Hermes Labs publishes the original teaching material under [CC BY 4.0](LICENSE). The source papers are by Rolando Bosch, Hermes Labs. Each notebook names its paper’s version DOI and identifies any adapted material. Linked materials retain the licenses specified by their maintainers.

[Hermes Labs on GitHub Sponsors](https://github.com/sponsors/hermes-labs-ai)
