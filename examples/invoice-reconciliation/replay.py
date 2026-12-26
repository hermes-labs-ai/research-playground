"""Replay a migration acceptance check on synthetic invoices (standard library only)."""
import sqlite3
import sys

SOURCE = [("A", 10000), ("B", 25000), ("C", 25000), ("D", 40000)]  # invoice, cents
LOADED = [("A", 10000), ("B", 25000), ("B", 25000), ("D", 40000)]  # B twice, C lost

# Each query lists the invoices that break one rule. An empty result means the rule holds.
RULES = {
    "missing": "SELECT invoice FROM source WHERE invoice NOT IN "
               "(SELECT invoice FROM target WHERE invoice IS NOT NULL)",
    "duplicated": "SELECT invoice FROM target GROUP BY invoice HAVING COUNT(*) > 1",
    "unexpected": "SELECT t.invoice FROM target t LEFT JOIN source s USING (invoice) "
                  "WHERE s.invoice IS NULL",
    "changed": "SELECT DISTINCT s.invoice FROM source s JOIN target t USING (invoice) "
               "WHERE s.cents IS NOT t.cents",
}


def totals_match(db):
    """The weak check: same row count and same sum."""
    query = "SELECT COUNT(*), SUM(cents) FROM "
    source, target = (db.execute(query + table).fetchone() for table in ("source", "target"))
    print(f"  source rows={source[0]} cents={source[1]} | target rows={target[0]} cents={target[1]}")
    return source == target


def find_breaks(db):
    """The acceptance gate: every source invoice arrives once, unchanged, with no extras."""
    found = {rule: [row[0] for row in db.execute(sql + " ORDER BY 1")] for rule, sql in RULES.items()}
    return {rule: invoices for rule, invoices in found.items() if invoices}


def report(db, title, expected):
    print(title)
    totals, breaks = totals_match(db), find_breaks(db)
    detail = "; ".join(f"{rule}: {', '.join(map(str, ids))}" for rule, ids in breaks.items())
    print(f"  count and sum: {'PASS' if totals else 'FAIL'}")
    print(f"  acceptance gate: {'FAIL (' + detail + ')' if breaks else 'PASS'}")
    return totals and breaks == expected  # totals match in all four scenarios by design


def main():
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE source (invoice TEXT PRIMARY KEY NOT NULL, cents INTEGER NOT NULL)")
    db.execute("CREATE TABLE target (invoice TEXT, cents INTEGER)")  # landing table, no key enforced
    db.executemany("INSERT INTO source VALUES (?, ?)", SOURCE)
    db.executemany("INSERT INTO target VALUES (?, ?)", LOADED)
    ok = [report(db, "1. As loaded", {"missing": ["C"], "duplicated": ["B"]})]

    db.execute("DELETE FROM target WHERE rowid = (SELECT MAX(rowid) FROM target WHERE invoice = 'B')")
    db.execute("INSERT INTO target SELECT * FROM source WHERE invoice = 'C'")
    ok.append(report(db, "2. After removing the extra B and loading C", {}))

    db.execute("UPDATE target SET invoice = 'E' WHERE invoice = 'C'")
    ok.append(report(db, "3. Negative control: C replaced by an unexpected E", {"missing": ["C"], "unexpected": ["E"]}))
    db.execute("UPDATE target SET invoice = 'C' WHERE invoice = 'E'")

    db.execute("UPDATE target SET cents = cents - 500 WHERE invoice = 'A'")
    db.execute("UPDATE target SET cents = cents + 500 WHERE invoice = 'D'")
    ok.append(report(db, "4. Negative control: 500 cents moved from A to D", {"changed": ["A", "D"]}))

    print(f"Replay {'behaved as expected' if all(ok) else 'DID NOT behave as expected'}")
    return 0 if all(ok) else 1


if __name__ == "__main__":
    sys.exit(main())
