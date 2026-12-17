# Which case is missing from the average?

Two reports say **passed** with an average of **1.0**. One scored every planned case. In the other, item C appears in the report but has no score. Counting rows alone misses the difference.

## Run the check

Use Python 3.10 or later in this folder. No packages, account or network access are needed. Run each command separately. The last two deliberately return exit code 1.

```sh
python3 check.py plan.json complete.json
python3 check.py plan.json gap.json
python3 check.py plan.json zero.json
```

| Report | Scores for A, B, C | Script status | Reported average | Possible passes out of three | 90% target |
| --- | --- | --- | --- | --- | --- |
| [Complete](complete.json) | 1, 1, 1 | passed | 1 | 3 | Met |
| [Gap](gap.json) | 1, 1, missing | passed | 1 | 2 to 3 | Open |
| [Zero](zero.json) | 1, 1, 0 | regression | 2/3 | 2 | Missed |

Open [gap.json](gap.json) and look at C’s empty `evaluations` list. The average in this example divides two passes by two scores. For the full plan, C can still go either way. A measured zero settles the question.

**Try a fourth case.** Remove C’s entire item row from a copy of the gap report. Leave [the plan](plan.json) unchanged. The possible range stays the same. The checker now reports one absent row instead of one unscored row.

## Check a saved result locally

Use the Langfuse Experiment Action’s `result_json` output for a **single script**. Keep the full report on your own machine. It can contain prompts, outputs and trace links. Make a separate plan with the exact script path and the expected string IDs from your fixed dataset version. Building this list from the report would hide omitted items.

```sh
python3 check.py my-plan.json my-result.json
python3 check.py my-plan.json - < my-result.json
```

The checker expects v1 field names, unique `item.id` values, equally weighted binary `exact_match` scores and a single `avg_accuracy` calculated as in the example below. A missing or null score counts as unscored. Other named metrics are ignored. The checker prints aggregate counts and fixed diagnostics. It never prints case contents or IDs.

| Exit | Meaning |
| --- | --- |
| 0 | The script passed, every planned ID has one score and at least 90% passed. |
| 1 | A regression, a score gap or a missed target needs attention. Even nine passes out of ten with one unknown leave a coverage gap. |
| 2 | The report cannot be assessed under these assumptions. Check for a script error, duplicate or unexpected IDs, repeated metrics, incompatible values or a conflicting average. |

The range assumes each unscored item could pass or fail. The 90% threshold uses whole counts. The checker tests the fields needed for this decision. It cannot validate the underlying grader, prove the plan is complete or replace the action’s own checks. For an interactive example of missing records and missing scores, try the [five-case browser check](https://hermes-labs.ai/research/examples/eval-coverage-check/index.html).

## Where the examples came from

We used the [Python threshold example](https://github.com/langfuse/experiment-action/blob/f3396799eb1650411ed1cf813ca80eeb56645d92/README.md#L131-L157) from v1.0.14 and the [uppercase fixture](https://github.com/langfuse/experiment-action/blob/f3396799eb1650411ed1cf813ca80eeb56645d92/tests/fixtures/e2e/experiment.py). Its run evaluator averages the exact-match scores present and returns zero when none exist. The [earlier documentation change](https://github.com/langfuse/experiment-action/pull/204) fixed a naming conflict in the examples. This exercise asks a separate question about the denominator.

A local runner stub used the fixture functions and Langfuse Python 4.6.0b1 on three invented letters. For the gap we withheld C’s evaluation. For zero we supplied a wrong output for C. We passed the resulting scores and any regression flag to the release’s [output builder](https://github.com/langfuse/experiment-action/blob/f3396799eb1650411ed1cf813ca80eeb56645d92/src/output.ts#L76-L92) with synthetic script metadata and validated each file against its [v1 schema](https://github.com/langfuse/experiment-action/blob/f3396799eb1650411ed1cf813ca80eeb56645d92/schemas/result-json.v1.schema.json). No live Langfuse service or hosted action ran. The omitted score was deliberate. This exercise establishes no frequency or fault in the service.

Run `python3 test_check.py` for the local tests.
