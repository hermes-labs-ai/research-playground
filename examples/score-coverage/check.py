"""Check one Langfuse action v1 report against an independent exact-match plan."""
import argparse
import json
import math
import sys
from pathlib import Path


class InvalidReport(ValueError):
    """Fixed diagnostic without report data."""


def require(ok, problem):
    if not ok:
        raise InvalidReport(problem)


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate JSON key")
    return result


def invalid_constant(_):
    raise InvalidReport("non-JSON number")


def load(stream):
    return json.load(stream, object_pairs_hook=unique, parse_constant=invalid_constant)


def names(rows, metric):
    require(isinstance(rows, list), "expected a list of evaluations")
    found = []
    for row in rows:
        require(isinstance(row, dict) and isinstance(row.get("name"), str)
                and "value" in row, "malformed evaluation")
        if row["name"] == metric:
            found.append(row["value"])
    require(len(found) <= 1, "duplicate metric")
    return found


def check(plan, report):
    require(isinstance(plan, dict) and set(plan) == {"script_path", "item_ids"},
            "expected a script path and item IDs")
    ids = plan["item_ids"]
    path = plan["script_path"]
    require(isinstance(path, str) and path.strip(), "invalid script path")
    require(isinstance(ids, list) and ids and
            all(isinstance(i, str) and i.strip() for i in ids), "invalid plan IDs")
    expected = set(ids)
    require(len(expected) == len(ids), "duplicate plan ID")
    require(report["schema_version"] == "v1", "unsupported schema")
    runs = report["results"]
    require(isinstance(runs, list) and len(runs) == 1, "expected exactly one script")
    run = runs[0]
    require(run["script_path"] == path, "script path differs from plan")
    status = run["status"]
    require(status in ("passed", "regression"), "script did not return a usable result")
    error = run["error"]
    if status == "passed":
        require(error is None, "passed script has an error")
    else:
        require(isinstance(error, dict) and error.get("is_regression") is True,
                "inconsistent regression status")
    result = run["experiment_result"]
    items = result["item_results"]
    require(isinstance(items, list), "expected a list of items")
    seen = set()
    scores = []
    for row in items:
        key = row["item"]["id"]
        require(isinstance(key, str) and key in expected, "unexpected item ID")
        require(key not in seen, "duplicate item ID")
        seen.add(key)
        matches = names(row["evaluations"], "exact_match")
        if not matches or matches[0] is None:
            continue
        value = matches[0]
        require(type(value) in (float, int) and value in (0, 1), "nonbinary exact_match")
        scores.append(int(value))
    avg = names(result["run_evaluations"], "avg_accuracy")
    require(avg and type(avg[0]) in (float, int) and 0 <= avg[0] <= 1, "invalid avg_accuracy")
    passed, scored, total = sum(scores), len(scores), len(ids)
    # The fixture returns 0.0 for an empty score list.
    require(math.isclose(avg[0], passed / scored if scored else 0, rel_tol=0, abs_tol=1e-12),
            "average disagrees with recorded scores")
    high = passed + total - scored
    outcome = "met" if 10 * passed >= 9 * total else "missed" if 10 * high < 9 * total else "open"
    print(f"Script {status} | avg_accuracy {avg[0]:.3f} | scored {scored}/{total}")
    print(f"Absent rows {total - len(seen)} | unscored rows {len(seen) - scored}")
    print(f"Possible passes {passed} to {high} of {total} | 90% target {outcome}")
    # A complete report is an extra requirement, even when the target is settled.
    return 0 if status == "passed" and scored == total and outcome == "met" else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("report", help="path to result_json, or - for standard input")
    args = parser.parse_args()
    try:
        with args.plan.open(encoding="utf-8") as f:
            plan = load(f)
        if args.report == "-":
            return check(plan, load(sys.stdin))
        with Path(args.report).open(encoding="utf-8") as f:
            return check(plan, load(f))
    except InvalidReport as exc:
        print(f"Cannot assess. Reason — {exc}.", file=sys.stderr)
        return 2
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        print("Cannot assess. Check the plan, one-script v1 report, IDs and metric values.",
              file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
