"""Recount the README's numbers from snapshot.json.gz and the two saved pip-audit reports. No network."""
import argparse
import gzip
import hashlib
import json
import sys
import zlib
from collections import defaultdict
from pathlib import Path

from check import compare, load, merge

HERE = Path(__file__).resolve().parent
SHA256 = "5e1fd38d17333d936160541baf1a1acd27dee093c82fc64f2cdcc0c31e012552"
EXPECTED = {
    "Advisory and package records checked": 14862,
    "Projects": 1624,
    "Records missing on the newest affected release": 465,
    "The same, with GHSA and PYSEC copies joined": 373,
    "Outside TensorFlow": 143,
    "  not reported on any release we asked about": 142,
    "  packages those are in": 85,
    "  reported on another release": 1,
    "  every record names the package first": 119,
    "  every record names it later": 20,
    "  some first, some later": 4,
    "TensorFlow": 230,
    "  TensorFlow, reported on another release": 218,
    "  TensorFlow, not reported on any release we asked about": 12,
    "  TensorFlow, newest affected release is 2.5.0": 114,
    "  TensorFlow, newest affected release is 2.7.0": 110,
    "GHSA record returned for the first of several packages": "601 of 605",
    "GHSA record returned for a later package": "1 of 1073",
    "  later packages with the GHSA ID only as an alias of a PyPA record": 1030,
    "Packages in the saved pip-audit reports": 88,
    "  only in -s pypi": 0,
    "  only in -s osv": 104,
    "  packages where -s pypi lists nothing and -s osv something": 39,
}


def digest(snapshot):
    return hashlib.sha256(json.dumps(snapshot, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def absent(wanted, vulns):
    return all(wanted.isdisjoint(ids) for ids in vulns)


def count_snapshot(snapshot):
    first_pass, second_pass, _ = snapshot["passes"]
    reported = defaultdict(set)  # package: every ID PyPI returned for any release we asked about
    for answers in snapshot["passes"]:
        for name, releases in answers.items():
            for _, vulns in releases.values():
                reported[name].update(i for ids in vulns for i in ids)

    checked, projects, missing = 0, set(), defaultdict(list)
    named = {"first": [0, 0], "later": [0, 0]}  # GHSA records with several packages: [returned as itself, all]
    alias_only = 0  # later packages where PyPI gives the GHSA ID only as an alias of a PYSEC record
    for record in snapshot["records"]:
        wanted = {record["id"], *record["aliases"]}
        for order, package in enumerate(record["packages"]):
            name, position = package["name"], "later" if order else "first"
            answers = [first_pass[name][v][1] for v in package["asked"] if v in first_pass.get(name, {})]
            if not answers:
                continue
            checked += 1
            projects.add(name)
            if record["id"].startswith("GHSA-") and len(record["packages"]) > 1:
                # PyPI's own ID for a record comes first, then its aliases.
                owners = {ids[0] for vulns in answers for ids in vulns if record["id"] in ids}
                named[position][0] += record["id"] in owners
                named[position][1] += 1
                alias_only += position == "later" and bool(owners) and all(i.startswith("PYSEC-") for i in owners)
            # A record counts only if a first-pass answer lacks it and the newest release still does.
            newest = second_pass.get(name, {}).get(package["newest"], [None, []])[1]
            if absent(wanted, newest) and any(absent(wanted, vulns) for vulns in answers):
                missing[name].append((wanted, [(position, package["newest"])]))

    # Join the GHSA and PYSEC copies of one vulnerability, then ask if any release reports it.
    pairs = [(name, {position for position, _ in seen}, bool(ids & reported[name]), {newest for _, newest in seen})
             for name, rows in missing.items() for ids, seen in merge(rows)]
    tensorflow = [p for p in pairs if p[0].startswith("tensorflow")]
    others = [p for p in pairs if not p[0].startswith("tensorflow")]
    return {
        "Advisory and package records checked": checked,
        "Projects": len(projects),
        "Records missing on the newest affected release": sum(map(len, missing.values())),
        "The same, with GHSA and PYSEC copies joined": len(pairs),
        "Outside TensorFlow": len(others),
        "  not reported on any release we asked about": sum(not p[2] for p in others),
        "  packages those are in": len({p[0] for p in others if not p[2]}),
        "  reported on another release": sum(p[2] for p in others),
        "  every record names the package first": sum(p[1] == {"first"} for p in others),
        "  every record names it later": sum(p[1] == {"later"} for p in others),
        "  some first, some later": sum(len(p[1]) == 2 for p in others),
        "TensorFlow": len(tensorflow),
        "  TensorFlow, reported on another release": sum(p[2] for p in tensorflow),
        "  TensorFlow, not reported on any release we asked about": sum(not p[2] for p in tensorflow),
        "  TensorFlow, newest affected release is 2.5.0": sum("2.5.0" in p[3] for p in tensorflow),
        "  TensorFlow, newest affected release is 2.7.0": sum("2.7.0" in p[3] for p in tensorflow),
        "GHSA record returned for the first of several packages": "{} of {}".format(*named["first"]),
        "GHSA record returned for a later package": "{} of {}".format(*named["later"]),
        "  later packages with the GHSA ID only as an alias of a PyPA record": alias_only,
    }


def count_reports():
    first, second = (load(HERE / "samples" / name) for name in ("pypi.json", "osv.json"))
    only_first, only_second = compare(first, second)
    return {
        "Packages in the saved pip-audit reports": len(first),
        "  only in -s pypi": sum(map(len, only_first.values())),
        "  only in -s osv": sum(map(len, only_second.values())),
        "  packages where -s pypi lists nothing and -s osv something": sum(
            not first[p] and bool(second[p]) for p in first),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, default=HERE / "snapshot.json.gz")
    args = parser.parse_args()
    try:
        snapshot = json.loads(gzip.decompress(args.snapshot.read_bytes()))
        counts = count_snapshot(snapshot) | count_reports()
        print(f"captured {snapshot['started']} to {snapshot['finished']}")
        print(f"OSV export sha256 {snapshot['source']['sha256']}\n")
    except (OSError, EOFError, zlib.error, ValueError, LookupError, TypeError, AttributeError) as exc:
        print(f"Could not run: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    for name, value in counts.items():
        print(f"{name:<67} {value}")
    if counts == EXPECTED and digest(snapshot) == SHA256:
        print("\nREPRODUCED: the snapshot and every count match the README.")
        return 0
    print("\nNOT REPRODUCED: the snapshot or a count differs from the README.")
    for name in counts:
        if counts[name] != EXPECTED.get(name):
            print(f"  {name.strip()}: expected {EXPECTED.get(name)}")
    print(f"  snapshot sha256 {digest(snapshot)}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
