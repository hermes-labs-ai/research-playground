#!/usr/bin/env python3
"""Rebuild the GitSkills sample from the pinned v1.1 dataset and measure it.

Prints the result as JSON and exits nonzero unless it equals result-v1.1.json.
"""

from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
import tempfile

import duckdb
import yaml

import measure

REVISION = "8eea51573fbc6064ac48164417a262017ce68d0c"
FILES = [
    f"https://huggingface.co/datasets/mvaccargiu/gitskills/resolve/{REVISION}"
    f"/data/artifacts/part-{part:05d}.parquet"
    for part in range(31)
]
EXPECTED = Path(__file__).with_name("result-v1.1.json")
SAMPLE_CONTENTS = 13_000
COLUMNS = ("file_sha", "filename", "location_class", "dedup_primary",
           "content_fetched", "content_sha_ok", "content")


def connect():
    connection = duckdb.connect()
    connection.execute("SET memory_limit = '1GB'")
    connection.execute("SET threads = 4")
    connection.execute("SET preserve_insertion_order = false")
    return connection


def select_sample(connection, files, contents):
    """Return the last hash and occurrence count of the lowest distinct hashes."""
    found, occurrences, cutoff = connection.execute("""
        SELECT COUNT(*), SUM(copies), MAX(file_sha) FROM (
            SELECT file_sha, COUNT(*) AS copies FROM read_parquet(?)
            GROUP BY file_sha ORDER BY file_sha LIMIT ?
        )
    """, [files, contents]).fetchone()
    if found != contents:
        raise SystemExit(f"Expected {contents} distinct contents, found {found}.")
    return cutoff, occurrences


def copy_sample(connection, files, cutoff, database):
    """Stream every occurrence up to the cutoff into SQLite, one file at a time."""
    database.execute("""
        CREATE TABLE artifacts (file_sha TEXT, filename TEXT, location_class TEXT,
            dedup_primary INTEGER, content_fetched INTEGER, content_sha_ok INTEGER, content TEXT)
    """)
    for number, file in enumerate(files, 1):
        rows = connection.execute(
            f"SELECT {', '.join(COLUMNS)} FROM read_parquet(?) WHERE file_sha <= ?", [file, cutoff])
        while batch := rows.fetchmany(500):
            database.executemany("INSERT INTO artifacts VALUES (?, ?, ?, ?, ?, ?, ?)", batch)
        print(f"Read file {number} of {len(files)}.", file=sys.stderr)
    database.commit()


def main():
    expected = json.loads(EXPECTED.read_text())
    if expected["provenance"]["dataset_revision"] != REVISION:
        raise SystemExit("The dataset revision differs from the one in result-v1.1.json.")
    population = expected["sample_population"]
    population = (population["distinct_contents"], population["file_occurrences"])

    controls = measure.self_test()
    with closing(connect()) as connection, tempfile.TemporaryDirectory(prefix="gitskills-") as scratch:
        cutoff, occurrences = select_sample(connection, FILES, SAMPLE_CONTENTS)
        if (SAMPLE_CONTENTS, occurrences) != population:
            raise SystemExit(
                f"Selected {SAMPLE_CONTENTS} contents and {occurrences} occurrences; "
                f"result-v1.1.json has {population[0]} and {population[1]}.")
        with closing(sqlite3.connect(Path(scratch) / "sample.db")) as database:
            copy_sample(connection, FILES, cutoff, database)
            result = measure.measure(database, population)

    result["provenance"] = {
        "dataset": "mvaccargiu/gitskills", "dataset_version": "1.1",
        "dataset_revision": REVISION, "highest_selected_hash": cutoff,
        "pyyaml": yaml.__version__, "synthetic_cases_passed": controls,
        "max_prefix_bytes": measure.MAX_PREFIX, "max_yaml_collection_depth": measure.MAX_DEPTH,
        "max_yaml_nodes": measure.MAX_NODES, "yaml_resolution": "YAML 1.2.2 Core",
    }
    print(json.dumps(result, indent=2, sort_keys=True))
    if result != expected:
        raise SystemExit("The rebuilt result differs from result-v1.1.json.")
    print("The rebuilt result equals result-v1.1.json.", file=sys.stderr)


if __name__ == "__main__":
    try:
        main()
    except duckdb.Error as error:
        raise SystemExit(f"Could not read the pinned dataset: {str(error).splitlines()[0]}") from None
    except (OSError, sqlite3.Error, ValueError, KeyError) as error:
        raise SystemExit(f"Rebuild failed: {type(error).__name__}: {error}") from None
