# Can different inputs print the same result?

**Five minutes · Python 3.10 or later · No packages or network required**

A colleague reports 55,132.77 hours between events. You run their code and see the
same figure. Could the inputs differ by an entire second?

## Make a prediction

In the [timing notebook](../notebooks/telemetry.ipynb), a table groups gaps by
duration. The last group contains 3,067 gaps longer than an hour. A second calculation
caps each gap at one hour. Imagine adding one second to the **sum** of the last
group, keeping its count fixed. Which printed figures should change? What if you
add an hour instead?

## Check all six notebooks

Download or clone this repository. From its root, run the following command with
a trusted copy. It executes local notebook code.

```sh
python3 replay/check.py
```

On Windows, use `py -3 replay/check.py`. The check reads the six files under
[notebooks](../notebooks), verifies the ordered code cells against
[recorded fingerprints](code-sha256.json), then starts a fresh Python process
for each notebook. Within a notebook, cells share state in order. The check
compares printed text with the [reference transcripts](expected), normalizing
line endings. A mismatch, an execution error or an unexpected notebook stops
the check with a nonzero exit. Run the original defaults before editing a copy.

Finally the runner changes one number in memory for each of two extra runs.
The notebook files stay unchanged. Compare the last two lines with your prediction.

## Interpret the difference

| Extra time in the last group | Raw hours displayed | Capped hours displayed | Time removed |
| --- | ---: | ---: | ---: |
| None | 55,132.77 | 8,996.36 | 83.68% |
| One second | 55,132.77 | 8,996.36 | 83.68% |
| One hour | 55,133.77 | 8,996.36 | 83.68% |

The displayed raw total uses two decimal places. Here, one extra second rounds
away. An hour survives rounding. The capped total uses only the number of gaps
in this group and the cap. Neither edit changes that count. Even the percentage
removed rounds to the same value in all three runs.

**Discuss in pairs.** One person has the printed transcripts. The other has the
code fingerprints. Who can distinguish the one-second edit? What else would you
need to verify the original events?

## What a match establishes

A match covers default printed output and the assertions reached by ordinary
Python execution. The reference transcripts came from the six notebooks at
[0840102](https://github.com/hermes-labs-ai/research-replay-labs/tree/0840102d35781d4e6fd456f8569a98673a054765/notebooks).
Record the checkout revision and the Python version printed by the runner
when comparing results. The fingerprints detect changes to code cells, including
embedded numbers. They exclude markdown, saved outputs and notebook metadata.
They cannot authenticate an unfamiliar checkout.

This exercise skips the optional LintLang comparison and does not emulate
Jupyter display behavior, validate a model, rerun the papers or fetch raw data.
To check how the timing table was derived, see the [DuckDB query](../queries/telemetry-gaps.sql).
The baseline uses aggregates adapted by Hermes Labs from
[TraceLab v0.0.2](https://github.com/uw-syfi/TraceLab/releases/tag/v0.0.2),
SyFI Lab, University of Washington, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Both changes are invented for this lesson.

For maintainers, run `python3 -m unittest discover -s replay` from the root.
When a lesson changes, review the new code and explain any changed results before
updating the fingerprints or transcripts. Preserve the original source credit.
