"""Show receiver rows before and after two interruptions in one refund."""
from check import exercise, verify


def main():
    for case in ("duplicate-effect", "commit-before-ack", "changed-amount"):
        result = exercise(case)
        verify(case, result)
        print(f"\n{case}")
        print("  ledger rows (kind, revision, cents)")
        for boundary, rows in result["snapshots"].items():
            print(f"  {boundary:20} {rows}")
        print(f"  {'after restart':20} {result['ledger']}")
        print(f"  approved {result['approval']}  attempts {result['attempts']}")
        print(f"  worker reported {result['report']}  ledger verdict {result['actual']}")


if __name__ == "__main__":
    main()
