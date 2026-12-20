"""Verify the published links and run both local datasets through SQLite."""
import csv
from pathlib import Path
import sqlite3
import unittest
from urllib.parse import parse_qs, urlsplit

from links import LESSONS, link

HERE = Path(__file__).resolve().parent


class QueryLinks(unittest.TestCase):
    def test_published_links(self):
        guide = (HERE / "README.md").read_text(encoding="utf-8").splitlines()
        for name, (urls, sql) in LESSONS.items():
            value = link(urls, sql)
            self.assertIn(f"[{name}]: {value}", guide)
            parsed = urlsplit(value)
            self.assertEqual(parse_qs(parsed.query), {"csv": urls})
            self.assertEqual(parse_qs(parsed.fragment.removeprefix("/data?")), {"sql": [sql]})

    def test_preserve_query_and_sources(self):
        urls = ["https://example.org/a.csv?a=1&b=2", "https://example.org/b+c.csv"]
        sql = "select 'a+b #1' as label"
        parsed = urlsplit(link(urls, sql))
        self.assertEqual(parse_qs(parsed.query)["csv"], urls)
        self.assertEqual(parse_qs(parsed.fragment.split("?")[1])["sql"], [sql])

    def test_saved_results(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        for name in ("losses", "pages"):
            for url in LESSONS[name][0]:
                path = HERE.parent / "examples" / url.split("/examples/")[1]
                with path.open(encoding="utf-8", newline="") as data:
                    rows = csv.reader(data)
                    cols = next(rows)
                    fields = ", ".join('"' + col.replace('"', '""') + '"' for col in cols)
                    db.execute(f'create table "{path.stem}" ({fields})')
                    params = ", ".join("?" for _ in cols)
                    db.executemany(f'insert into "{path.stem}" values ({params})', rows)

        sql = LESSONS["losses"][1]
        lost = db.execute(sql).fetchall()
        self.assertEqual([r[0] for r in lost], ["D12", "D13", "D17", "D48"])
        self.assertEqual(len(db.execute(sql.replace("REGRESSION", "FIXED")).fetchall()), 33)
        self.assertEqual(db.execute(LESSONS["pages"][1]).fetchall(), [
            ("Harbor", "PASS", "PASS", "PASS"),
            ("Review", "REVIEW", "PASS", "PASS"),
            ("Failing", "PASS", "FAIL", "FAIL"),
            ("Ferries", "FAIL", "FAIL", "NOT RUN"),
        ])
