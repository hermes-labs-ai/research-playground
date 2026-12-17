"""Recompute the two timing summaries in the unpacked teaching example."""

import csv
import hashlib
import json
import math
from collections import Counter
from decimal import Decimal
from pathlib import Path
from statistics import median

FILES = {"times.csv", "check_times.py", "worksheet.html"}


def describe(name, values, elapsed):
    if any(not math.isfinite(value) or value < 0 for value in values):
        raise ValueError("expected finite, nonnegative task runtimes")
    positive = [value for value in values if value > 0]
    return (name, len(values), values.count(0), median(values),
            len(positive), median(positive), elapsed)


def check(folder):
    graph = json.loads((folder / "ro-crate-metadata.json").read_bytes())["@graph"]
    parts = [item for item in graph if item["@id"] in FILES]
    if Counter(item["@id"] for item in parts) != Counter(FILES):
        raise ValueError("expected one metadata record per teaching file")
    for item in parts:
        data = (folder / item["@id"]).read_bytes()
        if hashlib.sha256(data).hexdigest() != item["sha256"]:
            raise ValueError("file differs from the metadata: " + item["@id"])

    with (folder / "times.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    expected = [("Sarek", 26, 15, 0, 11, 30, 518),
                ("ViralRecon", 203, 60, 1, 143, 1, 4309)]
    results = []
    for name, *_ in expected:
        times = [Decimal(row["runtimeInSeconds"]) for row in rows if row["run"] == name]
        elapsed, = {Decimal(row["makespanInSeconds"]) for row in rows if row["run"] == name}
        results.append(describe(name, times, elapsed))
    if results != expected or len(rows) != sum(row[1] for row in expected):
        raise ValueError("the timing comparison changed")
    return results


if __name__ == "__main__":
    print("run | tasks | zeros | median (s) | positive tasks | positive median (s) | elapsed (s)")
    for result in check(Path(__file__).resolve().parent):
        print(*result, sep=" | ")
