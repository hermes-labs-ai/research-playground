"""Drive only the Temporal SDK activity, with the harness supplying the retry."""
import json
import sqlite3
import sys

from temporalio import activity
from temporalio.testing import ActivityEnvironment

from worker import settle


def run(database, mode):
    @activity.defn(name="refund")
    def refund(snapshot: list[int]) -> str:
        with sqlite3.connect(database) as db:
            return settle(db, tuple(snapshot), mode)

    # This is the same snapshot as the authored Temporal history.
    return ActivityEnvironment().run(refund, [1, 18000])


if __name__ == "__main__":
    print(json.dumps({"report": run(*sys.argv[1:])}), flush=True)
