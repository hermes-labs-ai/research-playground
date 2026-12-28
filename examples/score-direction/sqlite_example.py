"""Save scores from SQLite full-text search for check.py. Run: python3 sqlite_example.py > scores.json"""
import json
import sqlite3

TEXTS = {
    "refund": "refund a cancelled order within thirty days",
    "parcel": "track a delayed parcel with the order number",
    "address": "change the delivery address before the parcel ships",
    "invoice": "download an invoice for a cancelled or completed order",
    "password": "reset a forgotten password from the sign in page",
}

database = sqlite3.connect(":memory:")
database.execute("CREATE VIRTUAL TABLE help USING fts5(name UNINDEXED, body)")
database.executemany("INSERT INTO help VALUES (?, ?)", TEXTS.items())

saved = []
for name in ("refund", "parcel", "invoice"):
    # Search for a stored text, so the exact match is known. OR also returns texts that share only some words.
    words = " OR ".join(TEXTS[name].split())
    rows = database.execute("SELECT name, bm25(help) FROM help WHERE help MATCH ? ORDER BY bm25(help)", [words])
    saved.append({"query": TEXTS[name], "exact_match": name,
                  "results": [{"id": found, "score": score} for found, score in rows]})
print(json.dumps(saved, indent=1))
