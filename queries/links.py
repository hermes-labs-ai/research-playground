"""Build Datasette Lite links for public CSVs. No network access required."""
import argparse
from pathlib import Path
from urllib.parse import urlencode

RAW = (
    "https://raw.githubusercontent.com/hermes-labs-ai/research-playground/"
    "22a00128633538ecdbf8b2bd55e046de1e836013/examples/"
)
CAPS = (
    "https://huggingface.co/datasets/hermes-labs-ai/precise-records-telemetry-aggregates/"
    "resolve/bc286c05c250481cf948a93ed9165ed6fb0809e5/activity_cap_sensitivity.csv"
)

LESSONS = {
    "caps": ([CAPS], """select cap_min, n, median_min, p90_min, sum_hours
from activity_cap_sensitivity
where stratum = 'TRUSTED'
order by cap_min"""),
    "losses": ([RAW + "donor-updates/paired.csv"], """select "case", model, first_row, status,
       extracted_status, calculated_goal
from paired
where change = 'REGRESSION'
order by "case", model"""),
    "pages": ([RAW + "page-evidence/files.csv", RAW + "page-evidence/pages.csv"],
              """select f.label, f.result as files_only,
       p.result as combined, p.page_result
from files f left join pages p using (row, label, url)
order by f.row"""),
}


def link(urls, sql):
    sources = urlencode([("csv", url) for url in urls])
    query = urlencode({"sql": sql})
    return f"https://lite.datasette.io/?{sources}#/data?{query}"


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--csv", action="append", help="Public CSV URL. Repeat for joins.")
    cli.add_argument("--sql", type=Path, help="File containing a public SQLite query.")
    args = cli.parse_args()
    if args.csv and args.sql:
        print(link(args.csv, args.sql.read_text(encoding="utf-8").strip()))
    elif args.csv or args.sql:
        cli.error("provide both --csv and --sql")
    else:
        for name, spec in LESSONS.items():
            print(name, link(*spec))
