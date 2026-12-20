# What did the summary hide?

Try three short SQL experiments in [Datasette Lite](https://github.com/simonw/datasette-lite). Each link loads public CSV data and runs an editable SQLite query in your browser. No account or installation needed. Allow a few seconds for Python to load. After each edit, select **Run SQL**.

## Same files, different totals

[Compare three time limits][caps] for the same 36,502 transcript files. Increasing the maximum gap counted between events from 5 to 30 minutes raises the sum from 777.6 to 1,166.0 hours. Which two percentiles stay put?

Change `'TRUSTED'` to `'TRUSTED+UWC'` and run the query again. Why is there only one row? The [published aggregates](https://huggingface.co/datasets/hermes-labs-ai/precise-records-telemetry-aggregates) give the expanded group only at 15 minutes. It includes the original files, so adding the groups would count some files twice. Neither total measures hours worked.

These are the deployment aggregates from [Precise Records, Unstable Meanings](https://doi.org/10.5281/zenodo.21652317). The [companion notebook](../notebooks/telemetry.ipynb) tests the same question on a separate dataset, TraceLab. [Rebuild the TraceLab timing table with DuckDB](telemetry-gaps.sql).

## A better score with four new errors

A revised workflow gets 44 of 48 fundraising examples right, up from 15. [Find the four answers that got worse][losses]. Which payment status did the model copy incorrectly? Look for the one wrong answer that still says the appeal is open.

Replace `'REGRESSION'` with `'FIXED'`. The 33 fixes and four losses explain the net gain of 29. [Inspect the recorded responses and the fictional payment rule](../examples/donor-updates).

## Two passes each time

[Join the two simulated site reports][pages]. Which site lost its pass and which replaced it? Compare the combined verdict with the page verdict for Ferries.

Add `where p.page_result <> 'NOT RUN'` before `order by`. Two of the three pages checked passed. Only two of the four planned sites passed both checks. [Compare the original exports](../examples/page-evidence) to see why the fourth page has no verdict.

## Make another exercise

Run `python3 queries/links.py` at the repository root to print the three links. To try your own public example, save a query such as `select * from paired limit 5` in `example.sql` and run

```sh
python3 queries/links.py --sql example.sql \
  --csv https://raw.githubusercontent.com/hermes-labs-ai/research-playground/22a00128633538ecdbf8b2bd55e046de1e836013/examples/donor-updates/paired.csv
```

Repeat `--csv` to join files. Choose different filenames and use their stems as table names. Pin public URLs to a revision and check that a browser on another site can fetch them. Anyone with the link can read both the URLs and the SQL. Keep private records and access tokens out of both.

[caps]: https://lite.datasette.io/?csv=https%3A%2F%2Fhuggingface.co%2Fdatasets%2Fhermes-labs-ai%2Fprecise-records-telemetry-aggregates%2Fresolve%2Fbc286c05c250481cf948a93ed9165ed6fb0809e5%2Factivity_cap_sensitivity.csv#/data?sql=select+cap_min%2C+n%2C+median_min%2C+p90_min%2C+sum_hours%0Afrom+activity_cap_sensitivity%0Awhere+stratum+%3D+%27TRUSTED%27%0Aorder+by+cap_min
[losses]: https://lite.datasette.io/?csv=https%3A%2F%2Fraw.githubusercontent.com%2Fhermes-labs-ai%2Fresearch-playground%2F22a00128633538ecdbf8b2bd55e046de1e836013%2Fexamples%2Fdonor-updates%2Fpaired.csv#/data?sql=select+%22case%22%2C+model%2C+first_row%2C+status%2C%0A+++++++extracted_status%2C+calculated_goal%0Afrom+paired%0Awhere+change+%3D+%27REGRESSION%27%0Aorder+by+%22case%22%2C+model
[pages]: https://lite.datasette.io/?csv=https%3A%2F%2Fraw.githubusercontent.com%2Fhermes-labs-ai%2Fresearch-playground%2F22a00128633538ecdbf8b2bd55e046de1e836013%2Fexamples%2Fpage-evidence%2Ffiles.csv&csv=https%3A%2F%2Fraw.githubusercontent.com%2Fhermes-labs-ai%2Fresearch-playground%2F22a00128633538ecdbf8b2bd55e046de1e836013%2Fexamples%2Fpage-evidence%2Fpages.csv#/data?sql=select+f.label%2C+f.result+as+files_only%2C%0A+++++++p.result+as+combined%2C+p.page_result%0Afrom+files+f+left+join+pages+p+using+%28row%2C+label%2C+url%29%0Aorder+by+f.row
