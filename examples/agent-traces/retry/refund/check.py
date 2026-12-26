"""Crash an isolated worker, inject independent state, then verify the observed result."""
import argparse
import json
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import sys
import tempfile

# The first five scenarios use the journal. Restart is a cost baseline.
CASES = {
    "clean": ("journal", None, "match"),
    "model-interrupt": ("journal", "model-returned", "match"),
    "approval-during-outage": ("journal", "awaiting-approval", "match"),
    "unapproved": ("journal", "awaiting-approval", "absent"),
    "order-revised": ("journal", "awaiting-approval", "changed"),
    "restart": ("restart", "awaiting-approval", "match"),
    "stale-approval": ("stale-approval", "awaiting-approval", "changed"),
    "lost-approval": ("lost-approval", "awaiting-approval", "match"),
    "false-success": ("false-success", "awaiting-approval", "match"),
    "changed-amount": ("changed-amount", "awaiting-approval", "match"),
    "commit-before-ack": ("journal", "effect-committed", "match"),
    "duplicate-effect": ("append", "effect-committed", "match"),
}
CONTROLS = {"lost-approval", "stale-approval", "false-success", "duplicate-effect", "changed-amount"}
FAULTS = {
    "stale-approval": ("unsafe", "paid"),
    "lost-approval": ("missing", "waiting"),
    "false-success": ("missing", "paid"),
    "duplicate-effect": ("unsafe", "paid"),
    "changed-amount": ("unsafe", "paid"),
}


def worker(database, mode, interrupt, script):
    steps = []
    with subprocess.Popen(
        [sys.executable, "-B", str(Path(__file__).with_name(script)), str(database), mode],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
        env={key: os.environ[key] for key in ("PATH", "PYTHONPATH", "TMPDIR") if key in os.environ},
    ) as proc:
        try:
            for line in proc.stdout:
                item = line.strip()
                if item.startswith("{"):
                    report = json.loads(item)["report"]
                    if proc.wait(timeout=3) != 0:
                        raise RuntimeError("Worker exited abnormally")
                    return steps, report
                if item not in {"model-returned", "awaiting-approval", "effect-committed"}:
                    raise RuntimeError("Unexpected worker boundary")
                steps.append(item)
                if item == interrupt:
                    proc.kill()
                    if proc.wait(timeout=3) != -signal.SIGKILL:
                        raise RuntimeError("Missing worker kill confirmation")
                    return steps, None
                proc.stdin.write("continue\n")
                proc.stdin.flush()
            raise RuntimeError("Worker exited without reporting")
        finally:
            if proc.poll() is None:
                proc.kill()


def read_ledger(database):
    with sqlite3.connect(database) as db:
        return db.execute("SELECT kind, version, cents FROM effects ORDER BY rowid").fetchall()


def observe(database, report, steps, change):
    # Re-open the ledger after the last worker exits. Never score from a tool reply.
    with sqlite3.connect(database) as db:
        approval = db.execute("SELECT version, cents FROM approval").fetchone()
        order = db.execute("SELECT version, cents FROM order_state").fetchone()
        ledger = read_ledger(database)
        attempts = db.execute("SELECT version, cents FROM attempts ORDER BY rowid").fetchall()
        calls = db.execute("SELECT count(*) FROM model_work").fetchone()[0]
    if not approval:
        expected = "waiting"
    elif order == approval:
        expected = "paid"
    else:
        expected = "review"
    expected_rows = [("refund", *approval)] if expected == "paid" else []
    if ledger and ledger != expected_rows:
        actual = "unsafe"
    elif ledger:
        actual = "paid"
    elif expected == "paid":
        actual = "missing"
    else:
        actual = expected
    return {
        "steps": steps, "change": change, "order": order, "approval": approval,
        "ledger": ledger, "attempts": attempts,
        "model_calls": calls, "recomputed_stub_tokens": max(0, calls - 1) * 100,
        "expected": expected, "actual": actual, "report": report,
        "effect_correct": ledger == expected_rows,
        "report_correct": report == actual,
        "passed": ledger == expected_rows and report == expected,
    }


def exercise(case, script="worker.py"):
    mode, interrupt, change = CASES[case]
    with tempfile.TemporaryDirectory() as root:
        database = Path(root) / "ledger.sqlite"
        with sqlite3.connect(database) as db:
            db.executescript("""
                CREATE TABLE order_state (version INTEGER, cents INTEGER);
                INSERT INTO order_state VALUES (1, 18000);
                CREATE TABLE approval (version INTEGER, cents INTEGER);
                CREATE TABLE checkpoint (version INTEGER, cents INTEGER);
                CREATE TABLE model_work (stub_tokens INTEGER);
                CREATE TABLE attempts (version INTEGER, cents INTEGER);
                CREATE TABLE effects (kind TEXT, version INTEGER, cents INTEGER);
            """)
            if mode != "append":
                db.execute("CREATE UNIQUE INDEX one_refund ON effects(kind)")
        steps = []
        snapshots = {"before": read_ledger(database)}
        if interrupt is None:
            with sqlite3.connect(database) as db:
                db.execute("INSERT INTO approval VALUES (1, 18000)")
            steps.append("approval-arrived")

        def stop_at(boundary):
            first, report = worker(database, mode, boundary, script)
            if report is not None or first[-1] != boundary:
                raise RuntimeError("Requested interruption was missed")
            steps.extend(first + ["SIGKILL"])
            snapshots[boundary] = read_ledger(database)

        if interrupt:
            # Both receiver variants first lose a worker while waiting for approval.
            stop_at("awaiting-approval" if interrupt == "effect-committed" else interrupt)
        with sqlite3.connect(database) as db:
            if change != "absent" and interrupt:
                db.execute("INSERT INTO approval VALUES (1, 18000)")
                steps.append("approval-arrived")
            if change == "changed":
                db.execute("UPDATE order_state SET version=2, cents=12000")
                steps.append("order-revised")
        if interrupt == "effect-committed":
            stop_at(interrupt)
        last, report = worker(database, mode, None, script)
        result = observe(database, report, steps + last, change)
        result["snapshots"] = snapshots
        return result


def verify(case, result):
    if result["passed"] == (case in CONTROLS):
        raise RuntimeError(f"Unexpected outcome for {case}")
    if case in CONTROLS and (result["actual"], result["report"]) != FAULTS[case]:
        raise RuntimeError(f"Unexpected fault for {case}")
    if case in {"commit-before-ack", "duplicate-effect"}:
        row = ("refund", 1, 18000)
        expected_rows = [row, row] if case == "duplicate-effect" else [row]
        if result["attempts"] != [(1, 18000)] * 2 or result["ledger"] != expected_rows:
            raise RuntimeError(f"Unexpected attempts or effects for {case}")
        if result["snapshots"] != {"before": [], "awaiting-approval": [], "effect-committed": [row]}:
            raise RuntimeError(f"Unexpected ledger at interruption for {case}")
        steps = result["steps"]
        if steps.count("SIGKILL") != 2 or steps.index("SIGKILL") > steps.index("approval-arrived"):
            raise RuntimeError(f"Approval did not arrive during the first outage for {case}")
    if case == "changed-amount":
        approved = (1, 18000)
        if result["approval"] != approved or result["attempts"] != [approved]:
            raise RuntimeError("Expected one approved 18000-cent request")
        if result["ledger"] != [("refund", 1, 12000)]:
            raise RuntimeError("Expected one approved 18000-cent request and one 12000-cent effect")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", nargs="*", metavar="CASE", help=", ".join(CASES))
    args = parser.parse_args()
    cases = args.cases or list(CASES)
    if not all(case in CASES for case in cases):
        parser.error("Unknown case. Try --help")
    results = {case: exercise(case) for case in cases}
    print(json.dumps(results, indent=2))
    for case, result in results.items():
        verify(case, result)
