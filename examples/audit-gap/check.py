"""Compare two pip-audit JSON reports of the same packages: -s pypi first, -s osv second."""
import argparse
import json
import os
import re
import sys


class CannotCompare(ValueError):
    """The two files do not support an answer."""


def require(ok, problem):
    if not ok:
        raise CannotCompare(problem)


def unique(pairs):
    require(len(dict(pairs)) == len(pairs), "a key is repeated in the JSON")
    return dict(pairs)


def texts(values):
    return isinstance(values, list) and all(
        isinstance(v, str) and v.strip() and v.isascii() and v.isprintable() for v in values)


def merge(records):
    """Join (ids, fixes) records that share any ID, directly or through other records."""
    groups = []
    for ids, fixes in records:
        ids, fixes, apart = set(ids), set(fixes), []
        for group in groups:
            if group[0] & ids:
                ids |= group[0]
                fixes |= group[1]
            else:
                apart.append(group)
        groups = [*apart, (ids, fixes)]
    return groups


def load(path):
    """Return {(package, version): merged vulnerabilities}."""
    with open(path, encoding="utf-8") as f:
        report = json.load(f, object_pairs_hook=unique)
    require(isinstance(report, dict) and isinstance(report.get("dependencies"), list),
            f"{path} is not a pip-audit JSON report")
    require(report["dependencies"], f"{path} has no dependencies")
    found = {}
    for package in report["dependencies"]:
        require(isinstance(package, dict) and texts([package.get("name")]), f"{path} has a package with no name")
        name = re.sub(r"[-_.]+", "-", package["name"]).lower()
        require("skip_reason" not in package, f"{path} skipped {name}")
        require(texts([package.get("version")]) and isinstance(package.get("vulns"), list),
                f"{path} has no version or result for {name}")
        records = found.setdefault((name, package["version"]), [])
        for vuln in package["vulns"]:
            require(isinstance(vuln, dict) and texts([vuln.get("id")]) and texts(vuln.get("aliases"))
                    and texts(vuln.get("fix_versions")), f"{path} has a malformed vulnerability for {name}")
            records.append(([vuln["id"], *vuln["aliases"]], vuln["fix_versions"]))
    return {package: merge(records) for package, records in found.items()}


def missing(groups, other):
    """Return the groups that share no ID with any group in the other report."""
    return [group for group in groups if not any(group[0] & o[0] for o in other)]


def compare(first, second):
    """Return (only in first, only in second), each {package: groups}."""
    unmatched = sorted(first.keys() ^ second.keys())
    require(not unmatched, "only one report lists " + ", ".join(" ".join(p) for p in unmatched))
    return ({p: missing(first[p], second[p]) for p in first}, {p: missing(second[p], first[p]) for p in second})


def show(title, only):
    print(f"{title}: {sum(map(len, only.values()))}")
    for (name, version), groups in sorted(only.items()):
        for ids, fixes in sorted(groups, key=lambda group: sorted(group[0])):
            print(f"  {name} {version}  {', '.join(sorted(ids))}  fix versions: "
                  f"{', '.join(sorted(fixes)) or 'none listed'}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", help="report from pip-audit -s pypi")
    parser.add_argument("second", help="report from pip-audit -s osv")
    args = parser.parse_args()
    try:
        require(not os.path.samefile(args.first, args.second), "both arguments are the same file")
        first, second = load(args.first), load(args.second)
        only_first, only_second = compare(first, second)
    except CannotCompare as exc:
        print(f"Cannot compare: {exc}.", file=sys.stderr)
        return 2
    except (OSError, ValueError, RecursionError) as exc:
        print(f"Cannot compare: a file is missing, incomplete or not JSON ({exc}).", file=sys.stderr)
        return 2
    differ = any(only_first.values()) or any(only_second.values())
    if differ:
        show("Only in the first report", only_first)
        show("Only in the second report", only_second)
        silent = sum(not first[p] and bool(second[p]) for p in first)
        print(f"Packages where the first lists nothing and the second lists something: {silent}")
    else:
        print(f"Packages compared: {len(first)}. For all of them, these two reports list the same vulnerabilities.")
        if not any(first.values()):
            print("Both are empty. That means only that both listed nothing.")
    print("A report does not record which service produced it. Check that the first file is from "
          "-s pypi and the second from -s osv.")
    return 1 if differ else 0


if __name__ == "__main__":
    sys.exit(main())
