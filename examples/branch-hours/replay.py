"""Offline library QA replay. Python 3.9+ with no packages or external calls."""
import argparse
import csv
import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def rows(file):
    with (ROOT / file).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def corpus(q, facts):
    # Remove the requested page for the missing-source control.
    return [f for f in facts if q["id"] != "14" or f["branch"] != q["branch"]]


def lexical(q, facts):
    def tokens(text):
        return set(re.findall(r"[a-z]+|[0-9]+", text.lower()))

    def render(d):
        day = date.fromisoformat(d)
        return f"{day.day} {day:%B %Y}"

    def overlap(f):
        terms = " ".join([f["branch"], render(f["from"]), render(f["to"]), f["close"]])
        return len(tokens(q["question"]) & tokens(terms))

    return sorted(facts, key=overlap, reverse=True)[:1]


def filtered(q, facts):
    if not q["date"] or not q["branch"]:
        return []
    weekday = str(date.fromisoformat(q["date"]).isoweekday())
    valid = [f for f in facts if f["branch"] == q["branch"]
             and f["from"] <= q["date"] <= f["to"] and weekday in f["weekdays"]]
    return [f for f in valid if f["from"] == f["to"]] or valid


def predict(q, facts, retriever):
    hits = retriever(q, corpus(q, facts))
    if not q["branch"] or not q["date"]:
        value = "ask_date" if not q["date"] else "ask_branch"
    else:
        value = hits[0]["close"] if len(hits) == 1 else "unknown"
    cite = "" if value in {"ask_date", "ask_branch", "unknown"} else hits[0]["source"]
    return dict(id=q["id"], retrieved=[f["id"] for f in hits], answer=value, citation=cite)


def grade(q, item, key, facts):
    seen = {f["id"]: f for f in corpus(q, facts)}
    expected = key["evidence"]
    hits = item["retrieved"]
    if not isinstance(hits, list) or any(i not in seen for i in hits):
        return "invalid trace"
    if expected and expected not in hits:
        return "retrieval"
    if item["answer"] != key["answer"]:
        return "answer" if expected else "missing evidence"
    if item["citation"] != (seen[expected]["source"] if expected else ""):
        return "citation"
    return "pass"


def score(items, questions, facts):
    keys = {row["id"]: row for row in rows("key.csv")}
    by_id = {p["id"]: p for p in items}
    ids = {q["id"] for q in questions}
    if len(items) != len(ids) or set(by_id) != ids or set(keys) != ids:
        raise ValueError("Supply exactly one result for every question ID")
    return [dict(**by_id[q["id"]], verdict=grade(q, by_id[q["id"]], keys[q["id"]], facts))
            for q in questions]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--answers", type=Path, help="Score a JSON array of external traces")
    parser.add_argument("--json", action="store_true", help="Print detailed results")
    args = parser.parse_args()
    facts, questions = rows("hours.csv"), rows("questions.csv")
    if args.answers:
        runs = {"external": json.loads(args.answers.read_text(encoding="utf-8"))}
    else:
        runs = {r.__name__: [predict(q, facts, r) for q in questions] for r in (lexical, filtered)}
    reports = {name: score(items, questions, facts) for name, items in runs.items()}
    if args.json:
        print(json.dumps(reports, indent=2))
        return
    for name, report in reports.items():
        print(name, sum(x["verdict"] == "pass" for x in report), "/", len(questions))
        for x in report:
            print(x["id"], ",".join(x["retrieved"]) or "-", x["answer"], x["verdict"])


if __name__ == "__main__":
    main()
