"""Local reference worker for the synthetic refund exercise."""
import json
import sqlite3
import sys


def boundary(step):
    # The driver owns the interrupt and decides whether this process may continue.
    print(step, flush=True)
    if sys.stdin.readline() != "continue\n":
        raise SystemExit("Missing controller acknowledgement")


def propose(db):
    previous = db.execute("SELECT version, cents FROM order_state").fetchone()
    db.execute("INSERT INTO model_work VALUES (100)")
    db.commit()
    boundary("model-returned")
    return previous


def settle(db, previous, mode):
    boundary("awaiting-approval")
    approval = db.execute("SELECT version, cents FROM approval").fetchone()
    current = db.execute("SELECT version, cents FROM order_state").fetchone()
    if not approval or mode == "lost-approval":
        return "waiting"
    if approval != previous or (previous != current and mode != "stale-approval"):
        return "review"

    if mode != "false-success":
        db.execute("INSERT INTO attempts VALUES (?, ?)", previous)
        if mode == "append":
            # Deliberately unsafe receiver for the duplicate control.
            db.execute("INSERT INTO effects VALUES ('refund', ?, ?)", previous)
        elif mode == "changed-amount":
            # Deliberately corrupt the receiver's amount after the approval check.
            db.execute("INSERT INTO effects VALUES ('refund', ?, 12000)", (previous[0],))
        else:
            db.execute("INSERT OR IGNORE INTO effects VALUES ('refund', ?, ?)", previous)
        db.commit()
        boundary("effect-committed")
    return "paid"


def run(database, mode):
    with sqlite3.connect(database) as db:
        previous = db.execute("SELECT version, cents FROM checkpoint").fetchone()
        if previous is None:
            previous = propose(db)
            if mode != "restart":
                db.execute("INSERT INTO checkpoint VALUES (?, ?)", previous)
                db.commit()
        return settle(db, previous, mode)


if __name__ == "__main__":
    print(json.dumps({"report": run(*sys.argv[1:])}), flush=True)
