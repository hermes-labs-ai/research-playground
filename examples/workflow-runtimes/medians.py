"""Measure how removing recorded zeros changes per-file medians. No extraction."""

import argparse
import hashlib
import json
import tarfile
from statistics import median

from check import runtimes

REVISION = "2ad063fa93db9e6803c34b5644ca91d175d061a4"
MANIFEST = "43ac6ee954bca0607883a0d694d39a79e24e91077710ab04237c5e69b47d4b58"


def measure(document):
    values = runtimes(document).values()
    recorded = [value for value in values if value is not None]
    positive = [value for value in recorded if value > 0]
    return {
        "planned": len(values),
        "recorded": len(recorded),
        "zeros": len(recorded) - len(positive),
        "median_seconds": median(recorded) if recorded else None,
        "positive_median_seconds": median(positive) if positive else None,
    }


def summarize(rows):
    totals = {
        key: sum(row[key] for row in rows.values())
        for key in ("planned", "recorded", "zeros")
    }
    affected = {path: row for path, row in sorted(rows.items()) if row["zeros"]}
    return {
        "files": len(rows),
        **totals,
        "files_with_zeros": len(affected),
        "changed_medians": sum(
            row["positive_median_seconds"] is not None
            and row["median_seconds"] != row["positive_median_seconds"]
            for row in affected.values()
        ),
        "files_without_positive_times": sum(
            row["positive_median_seconds"] is None for row in rows.values()
        ),
        "comparisons": affected,
    }


def analyze(archive):
    prefix = f"WfInstances-{REVISION}/"
    rows = {}
    manifest = []
    with tarfile.open(fileobj=archive, mode="r|gz") as stream:
        for member in stream:
            if not member.name.endswith(".json"):
                continue
            path = member.name.removeprefix(prefix)
            if not member.name.startswith(prefix) or not member.isfile() or path in rows:
                raise ValueError(f"unexpected or duplicate member: {member.name}")
            raw = stream.extractfile(member).read()
            manifest.append(f"{path}\t{hashlib.sha256(raw).hexdigest()}\n")
            rows[path] = measure(json.loads(raw))
    digest = hashlib.sha256("".join(sorted(manifest)).encode()).hexdigest()
    if digest != MANIFEST:
        raise ValueError("JSON file set differs from the pinned WfInstances archive")
    return summarize(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", help="WfInstances tar.gz at " + REVISION)
    with open(parser.parse_args().archive, "rb") as archive:
        print(json.dumps(analyze(archive), indent=2))
