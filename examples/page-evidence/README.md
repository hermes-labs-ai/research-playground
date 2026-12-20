# Two passes, different sites

A team checks four agent websites before a demo. Two pass. The team adds a page check and two still pass. **Would you show the same two sites?**

Open the [first export](files.csv) and pick two rows. Compare your choices with the [second export](pages.csv). Both come from Cognizant AI Lab’s agentic-web batch runner using its simulated sites and page checks. No live website, browser session or model was evaluated.

[Join the exports in your browser](../../queries#two-passes-each-time) to see the two results side by side.

## Read both columns

| Planned site | Files only, result / page | With page checks, result / page |
| --- | --- | --- |
| 1 · Harbor | PASS / NOT RUN | PASS / PASS |
| 2 · Review | REVIEW / NOT RUN | PASS / PASS |
| 3 · Failing | PASS / NOT RUN | FAIL / FAIL |
| 4 · Ferries | FAIL / NOT RUN | FAIL / NOT RUN |

Only Harbor stays in the passing pair. Row 2 clears review and replaces row 3. Row 4 fails at the file stage, so calling it a second failed page would be wrong.

The first export has **zero page verdicts**. The second has **three**, two passes and one failure. Two of four planned sites now have a pass in both columns. Two of three page verdicts are passes. Those fractions answer different questions.

This is a change in what was checked. The example gives no evidence of a site getting better or worse. The [batch guide](https://github.com/cognizant-ai-labs/agentic-web/blob/295c757a81b70408c2fc8dce4f69ebde1fa45461/conformance/judging.md) explains the files-only result. It is a useful preliminary check.

## Compare locally

From this directory, run the following with Python 3.10 or later. Both commands use only the standard library.

```sh
python3 compare.py
python3 -m unittest test_compare.py
```

Try removing row 3 from a copy of the second export. Supply that copy with `--second`. The comparison stops and reports the missing row. It keeps the [planned list](sites.txt) fixed so an omitted failure cannot improve the count.

For another batch, keep a copy of the original ordered input **before** running checks. Use one unique HTTPS URL and a label per line, with no blanks or comments. Save both CSVs separately.

```sh
python3 compare.py --plan plan.txt --first first.csv --second second.csv
```

The reader matches row number, URL and label exactly. It accepts extra columns and reordered export rows. Changed labels, masked URLs that differ from the plan, and duplicate or missing rows stop comparison. Keep private exports local. Only row numbers, statuses and totals appear in the report. A page verdict here means a recorded PASS or FAIL. When a page is PENDING or INCOMPLETE, its result column can still show a file pass. The [runner’s counting rule](https://github.com/cognizant-ai-labs/agentic-web/blob/295c757a81b70408c2fc8dce4f69ebde1fa45461/conformance/batch_run.mjs#L2167-L2187) excludes both from the batch pass total. The reader follows that rule. It does not validate the underlying evidence or decide eligibility.

## Recreate the four rows

Use Node 24.21.0 and a fresh checkout of [agentic-web](https://github.com/cognizant-ai-labs/agentic-web). The download needs network access. The selected [upstream test](https://github.com/cognizant-ai-labs/agentic-web/blob/295c757a81b70408c2fc8dce4f69ebde1fa45461/tests/conformance/batch_run.test.mjs#L1942) supplies the stand-ins. No accounts or provider keys are needed.

```sh
lesson="$PWD"
git clone https://github.com/cognizant-ai-labs/agentic-web.git
cd agentic-web
git checkout --detach 295c757a81b70408c2fc8dce4f69ebde1fa45461
env -i PATH="$PATH" node --test --test-name-pattern='^the page pass checks Chrome and the keys once,' \
  --import "$lesson/reproduce.mjs" tests/conformance/batch_run.test.mjs
for name in sites.txt files.csv pages.csv; do
  cmp "$lesson/$name" "replay-exports/$name" || exit 1
done
```

The hook runs the same input once more with file checks alone. It saves the planned list and five columns of each export before the test cleans up. It creates a new `replay-exports` directory and refuses to overwrite one. The CSVs are projections of synthetic runs, independent of any contest submission or judging decision.
