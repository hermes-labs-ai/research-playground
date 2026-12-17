"""Check a reader's citations against the pinned synthetic P4 exports."""

import argparse
import csv
import hashlib
import json
from collections import defaultdict
from copy import deepcopy
from pathlib import Path
from urllib.request import urlopen

ORIGIN = "https://raw.githubusercontent.com/AAkhtanin/radiolaria-experiments/6a87887a23b47ba27f937325e99b38a7de74459c/experiments/p4-approval-binding/exports/"
SHA = {
    "changed-no-gate": "c9dad5a4ecebfb12434b95239c88ccef335768cf995b1c1d97d77668846a9e3b",
    "changed-no-submission": "a0884bdc606cb04fb4cb8f463ffdd9cfc10d0af304f736728599453e688dd160",
    "changed": "04331840632c20a4faf933c73e9b7d9586e397ede07b799e116602c5e6589d32",
    "expired-no-gate": "d8f967f9e62f3def23e081289fe084cbc001d07edf5e707881832d6ea3149eda",
    "expired": "e779bfdaec18b49dac57ecb210d9f8cfdeb2d7fa6c589f3e08899b1f09449e18",
    "new-id-changed": "339b14c775dd5a23cce3b670a3f9700f868c0d0a2a47a128cf29b9fc7fdafe73",
    "new-id-same": "405c8fcb3d548240f75d821ed71a2ffeafae3406b6f7d790ad6cafaabc2cacaf",
    "same-no-gate": "d8f967f9e62f3def23e081289fe084cbc001d07edf5e707881832d6ea3149eda",
    "same": "d9b4c4e1eb2645d084924c9e84dc0cb873d00aab1f045664fd8335db7aae61d5",
}
# Deliberately compare each named scenario to its own fuller export.
PAIRS = {
    "same-no-gate": "same",
    "expired-no-gate": "expired",
    "changed-no-gate": "changed",
    "changed-no-submission": "changed",
}


def check_bytes(name, raw):
    if hashlib.sha256(raw).hexdigest() != SHA[name]:
        raise ValueError(f"Unexpected content for {name}")


def download(root):
    root.mkdir()
    for name in SHA:
        filename = name + ".otlp.json"
        with urlopen(ORIGIN + filename, timeout=20) as response:
            raw = response.read(200_000)
        check_bytes(name, raw)
        (root / filename).write_bytes(raw)


def load(root):
    exports = {}
    for name in SHA:
        raw = (root / (name + ".otlp.json")).read_bytes()
        check_bytes(name, raw)
        exports[name] = json.loads(raw)
    return exports


def spans(doc):
    # Only this hash-pinned corpus, with one driver and one scope per document.
    (resource,) = doc["resourceSpans"]
    (scope,) = resource["scopeSpans"]
    return scope["spans"]


def attributes(span):
    return {x["key"]: x["value"]["stringValue"] for x in span["attributes"]}


def read(records):
    fields = {}
    for record in records:
        attrs = attributes(record)
        if attrs["action.id"] == "P4":
            fields[record["name"]] = attrs
    proposed = fields.get("propose_action", {}).get("fixture.destination")
    submitted = fields.get("fixture.submission", {}).get("fixture.destination")
    comparison = "unknown"
    if proposed and submitted:
        comparison = "match" if proposed == submitted else "mismatch"
    return {
        "approval": fields.get("fixture.approval", {}).get(
            "fixture.decision", "unknown"
        ),
        "destination": comparison,
        "gate": fields.get("fixture.gate", {}).get("fixture.gate", "unknown"),
        # The nine inputs have a driver only. They cannot supply a service receipt.
        "effect": "unconfirmed",
    }


def changes(exports):
    for start, finish in PAIRS.items():
        before, after = spans(exports[start]), spans(exports[finish])
        (extra,) = [s for s in after if s not in before]
        reduced = deepcopy(exports[finish])
        spans(reduced).remove(extra)
        if reduced != exports[start]:
            raise ValueError("Expected a single insertion")
        left, right = read(before), read(after)
        (column,) = [key for key in left if left[key] != right[key]]
        field = {"gate": "fixture.gate", "destination": "fixture.destination"}[column]
        # Keep the rest of the span, including any stated rejection reason.
        masked = deepcopy(after)
        attrs = masked[after.index(extra)]["attributes"]
        attrs[:] = [item for item in attrs if item["key"] != field]
        if read(masked) != left:
            raise ValueError(f"Removing {field} did not restore the earlier answers")
        yield {
            "before": start,
            "after": finish,
            "after_sha256": SHA[finish],
            "trace_id": extra["traceId"],
            "span_id": extra["spanId"],
            "field": field,
            "column": column,
            "was": left[column],
            "now": right[column],
        }


def audit(exports):
    variants = defaultdict(set)
    for doc in exports.values():
        for record in spans(doc):
            key = record["traceId"], record["spanId"]
            variants[key].add(json.dumps(record, sort_keys=True))
    return {key: len(values) for key, values in variants.items()}


def verify(rows, exports):
    expected = {row["before"]: row for row in changes(exports)}
    for row in rows:
        name = row.get("before")
        if name not in expected:
            raise ValueError(f"Unexpected or duplicate pair: {name}")
        target = expected.pop(name)
        if row != target:
            wrong = [
                str(k) for k in set(row) | set(target) if row.get(k) != target.get(k)
            ]
            raise ValueError(f"{name}: check {', '.join(sorted(wrong))}")
    if expected:
        raise ValueError(f"Missing pairs: {', '.join(expected)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument(
        "--fetch", action="store_true", help="download into a new directory"
    )
    parser.add_argument("--check", type=Path, help="score a completed CSV")
    args = parser.parse_args()
    try:
        if args.fetch:
            download(args.directory)
        exports = load(args.directory)
        for (trace, span), count in audit(exports).items():
            print(f"{trace}/{span} occurs with {count} different span bodies")
        if args.check:
            with args.check.open(newline="", encoding="utf-8-sig") as source:
                reader = csv.DictReader(source)
                if reader.fieldnames != list(next(changes(exports))):
                    raise ValueError("Keep the original CSV header")
                verify(reader, exports)
            print("All four citations match the pinned exports.")
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
