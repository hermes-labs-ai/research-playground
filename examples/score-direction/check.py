"""Report whether saved search scores fall or rise from the first result to the last."""
import argparse
import json
import math
import sys
from itertools import pairwise

FALL, RISE, MIXED, UNDECIDED = STATES = (
    "scores fall with rank", "scores rise with rank", "mixed", "not decidable")


class CannotRead(ValueError):
    """The file does not have the expected shape."""


def require(ok, problem):
    if not ok:
        raise CannotRead(problem)


def unique(pairs):
    require(len(dict(pairs)) == len(pairs), "a key is repeated in the JSON")
    return dict(pairs)


def is_id(value):
    return type(value) in (int, str)


def load(path):
    with open(path, encoding="utf-8") as f:
        queries = json.load(f, object_pairs_hook=unique)
    require(isinstance(queries, list) and queries, "expected a list of queries")
    for number, query in enumerate(queries, 1):
        require(isinstance(query, dict) and isinstance(query.get("results"), list),
                f"query {number} has no list of results")
        require(isinstance(query.get("query", ""), str), f"the text of query {number} is not text")
        require(all(isinstance(r, dict) and is_id(r.get("id")) for r in query["results"]),
                f"query {number} has a result without an ID")
    return queries


def usable(score):
    return type(score) is int or type(score) is float and math.isfinite(score)


def direction(scores):
    """Return (state, note) for the scores in returned order."""
    if len(scores) < 2:
        return UNDECIDED, "fewer than two results"
    if not all(map(usable, scores)):
        return UNDECIDED, "a score is missing or is not a finite number"
    if len(set(scores)) == 1:
        return UNDECIDED, "all scores are equal"
    pairs = list(pairwise(scores))
    note = "some scores are equal" if len(set(scores)) < len(scores) else ""
    if all(a >= b for a, b in pairs):
        return FALL, note
    if all(a <= b for a, b in pairs):
        return RISE, note
    return MIXED, note


def exact_position(query):
    """Say whether the exact match held the single highest or lowest returned score."""
    results, name = query["results"], query["exact_match"]
    scores = [r.get("score") for r in results]
    own = [r.get("score") for r in results if is_id(name) and r["id"] == name]
    if len(own) != 1 or len(scores) < 2 or not all(map(usable, scores)):
        return UNDECIDED
    for position, end in (("highest", max(scores)), ("lowest", min(scores))):
        if own[0] == end:
            return position if scores.count(end) == 1 else UNDECIDED
    return "neither"


def show_cutoff(results, cutoff):
    kept, dropped, unknown = [], [], []
    for rank, result in enumerate(results, 1):
        score, label = result.get("score"), f"#{rank} {json.dumps(result['id'])}"
        if usable(score):
            (kept if score >= cutoff else dropped).append(f"{label} {score}")
        else:
            unknown.append(label)
    for verb, group in (("keeps", kept), ("drops", dropped), ("cannot compare", unknown)):
        if group or verb != "cannot compare":
            print(f"    {verb} {len(group)} of {len(results)}: {', '.join(group) or 'none'}")


def check(queries, cutoff=None):
    """Print the facts and return the exit code."""
    states = []
    if cutoff is not None:
        print(f"Rule: keep scores at or above {cutoff}")
    for number, query in enumerate(queries, 1):
        state, note = direction([r.get("score") for r in query["results"]])
        states.append(state)
        label = f" {json.dumps(query['query'])}" if "query" in query else ""
        print(f"Query {number}{label}: {state}{f' ({note})' if note else ''}")
        if cutoff is not None:
            show_cutoff(query["results"], cutoff)

    print(f"\nQueries: {len(queries)}")
    for state in STATES:
        print(f"{state}: {states.count(state)}")

    exact = [exact_position(q) for q in queries if "exact_match" in q]
    if exact:
        print(f"\n{len(exact)} of {len(queries)} queries name an exact match. Among the returned scores, it held")
        for position in ("highest", "lowest"):
            print(f"  the single {position} score: {exact.count(position)} of {len(exact)} queries")
        print(f"  neither: {exact.count('neither')}\n  could not be decided: {exact.count(UNDECIDED)}")
    else:
        print("\nNo query names an exact match, so only the order of the scores was checked.")

    if RISE in states:
        print("\nWhere scores rise, a later step that treats higher as better would reverse this order.\n"
              "Some libraries return distances on purpose, so rising scores are not a bug by themselves.")
        return 1
    if {"lowest", "neither"} & set(exact):
        print("\nThe exact match did not hold the highest score in every query. Find out whether lower means\n"
              "closer here, or whether the search prefers another text.")
    return 0 if set(states) == {FALL} and set(exact) <= {"highest"} else 2


def finite(text):
    value = float(text)
    if not math.isfinite(value):
        raise ValueError(text)
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scores", help="JSON file with a list of queries and their results")
    parser.add_argument("--cutoff", type=finite, metavar="X",
                        help="show what a rule that keeps scores at or above X would keep and drop")
    args = parser.parse_args()
    try:
        queries = load(args.scores)
    except CannotRead as exc:
        print(f"Cannot read the scores: {exc}.", file=sys.stderr)
        return 2
    except (OSError, ValueError, RecursionError) as exc:
        print(f"Cannot read the scores: the file is missing, incomplete or not JSON ({exc}).", file=sys.stderr)
        return 2
    return check(queries, args.cutoff)


if __name__ == "__main__":
    sys.exit(main())
