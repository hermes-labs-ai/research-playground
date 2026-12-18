# Did the pilot help?

A fictional help desk tries an AI assistant. Before the pilot, 66 of 100 requests were resolved within 48 hours. During the pilot, 79 of 100 were. **Would you expand it?**

[Change the counts in your browser](https://molab.marimo.io/github/hermes-labs-ai/research-replay-labs/blob/main/examples/pilot-mix/pilot_mix.py/wasm) or work through the table below. All counts are invented. Use fictional examples in the hosted notebook.

| Requests resolved within 48 hours | Before | During pilot |
| --- | ---: | ---: |
| Directory lookups | 18 of 20 (90%) | 68 of 80 (85%) |
| Case reviews | 48 of 80 (60%) | 11 of 20 (55%) |
| All requests | 66 of 100 | 79 of 100 |

Both types fell five percentage points. The help desk handled far more lookups during the pilot, and those have a higher on-time rate in both weeks.

## Hold the workload mix fixed

Apply the pilot rates to the earlier 20 lookups and 80 reviews. That gives 17 timely lookups and 44 timely reviews. **61%** would be on time at the earlier mix. The observed increase of 13 points becomes a decrease of 5 points. The 61% is an estimate under a different mix. The desk actually resolved 79 on time.

Try moving two pilot case reviews from late to on time. Enter 13 on time and 7 late. The adjusted result rises to 69%. Which type still deserves attention?

## Plan the comparison before a pilot

1. Choose one service outcome. Here the clock runs from intake through resolution, including transfers. The first acknowledgement alone earns no credit.
2. Classify each request once at intake using the same two definitions in both periods. Choose a reference mix in advance. This example uses the earlier period.
3. Wait until every request has had 48 hours. Keep unresolved requests in the late count. Reconcile counts against intake totals before entering them. The calculator cannot detect omitted cases or duplicates.
4. Pause if either type has no cases in either period. A zero success rate and an unobserved rate mean different things.
5. Check staffing, difficulty within each type and whether the resolution was correct. This descriptive comparison cannot attribute a change to AI. Small groups can move sharply with one case.

## Use it with a team

[Download the one-page Excel worksheet](https://raw.githubusercontent.com/hermes-labs-ai/research-replay-labs/main/examples/pilot-mix/Pilot-comparison.xlsx) to keep an editable comparison. Open it in a spreadsheet app with automatic calculation enabled. Save a fresh copy and edit only the eight yellow counts in C7 to D10. The worksheet has no macros, external links or upload step. Keep private data out of shared copies.

As a check, change C10 to 13 and D10 to 7. The pilot column should show 81% as observed and 69% at the earlier mix. If a group has no requests or a count is invalid, the comparison pauses. Only use counts if you can reconcile them to the original intake totals.

**Considering a live rollout?** If the numbers disagree, identify the decision at stake, what starts and stops the clock, and which requests your dashboard leaves out. You can [ask Hermes Labs for a quote for a paid measurement review](https://hermes-labs.ai/#written-brief). Use a fictional example. The link opens a blank brief and sends no worksheet values.

## Run locally

With [uv](https://docs.astral.sh/uv/), run these commands in this directory. The first run downloads marimo. The notebook uses eight counts and needs no model or API key.

```sh
uvx marimo@0.26.1 run --sandbox pilot_mix.py
uv run --no-project --with marimo==0.26.1 python -B -m unittest test_pilot_mix
```

To rebuild the worksheet from its source, run `uv run build_sheet.py`. This replaces the example workbook in this folder. Keep edited copies elsewhere. To check the formulas with LibreOffice Calc on your path, run `uv run check_sheet.py`.

Hermes Labs · [CC BY 4.0](../../LICENSE)
