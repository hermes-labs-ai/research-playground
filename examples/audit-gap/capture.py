"""Rebuild snapshot.json.gz from a fresh OSV export and live PyPI answers. Needs the packaging library."""
import argparse
import gzip
import hashlib
import io
import json
import sys
import time
import urllib.error
import urllib.request
import zipfile
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from check import merge
from packaging.utils import canonicalize_name
from packaging.version import InvalidVersion, Version

EXPORT = "https://storage.googleapis.com/osv-vulnerabilities/PyPI/all.zip"
HEADERS = {"User-Agent": "advisory-gap-capture/1.0"}


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def fetch(url):
    """Return (body, headers), or (None, None) for a 404. Any other failure stops the capture."""
    for wait in (2, 10, 30, None):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=60) as response:
                return response.read(), response.headers
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None, None
            if wait is None:
                raise
        except (OSError, EOFError):
            if wait is None:
                raise
        time.sleep(wait)


def every(function, items):
    items = sorted(items)
    with ThreadPoolExecutor(8) as pool:
        return dict(zip(items, pool.map(function, items), strict=True))


def live_releases(project):
    """Return the releases that still have files, by parsed version."""
    body, _ = fetch(f"https://pypi.org/pypi/{project}/json")
    live = {}
    for text, files in (json.loads(body)["releases"] if body else {}).items():
        try:
            if files:
                live[Version(text)] = text
        except InvalidVersion:
            pass
    return live


def ask(release):
    """Return [time, [[id, *aliases], ...]] for one (project, version)."""
    body, _ = fetch("https://pypi.org/pypi/{}/{}/json".format(*release))
    if body is None:
        raise RuntimeError(f"{release} disappeared during the capture. Run it again.")
    return [now(), [[v["id"], *v["aliases"]] for v in json.loads(body)["vulnerabilities"] if not v.get("withdrawn")]]


def read_export(data):
    """Return the advisories that are neither withdrawn nor malware reports."""
    advisories = []
    with zipfile.ZipFile(io.BytesIO(data)) as export:
        for name in export.namelist():
            record = {} if name.startswith("MAL-") else json.loads(export.read(name))
            affected = defaultdict(set)
            for item in record.get("affected", []):
                if item.get("package", {}).get("ecosystem") == "PyPI":
                    affected[canonicalize_name(item["package"]["name"])].update(item.get("versions", []))
            if affected and not record.get("withdrawn"):
                advisories.append((record["id"], record.get("aliases", []), affected))
    return sorted(advisories, key=lambda a: a[0])


def cover(listed):
    """Pick releases so that every advisory lists at least one of them."""
    picked, left = [], list(listed)
    while left:
        counts = Counter(v for versions in left for v in versions)
        best = max(counts, key=lambda v: (counts[v], v))
        picked.append(best)
        left = [versions for versions in left if best not in versions]
    return picked


def newest(versions):
    return max([v for v in versions if not v.is_prerelease] or versions)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--export", type=Path, help="use a saved all.zip instead of downloading one")
    args = parser.parse_args()
    if args.export:
        data, modified = args.export.read_bytes(), "saved file"
    else:
        data, headers = fetch(EXPORT)
        modified = headers["Last-Modified"]
    source = {"url": EXPORT, "last_modified": modified, "sha256": hashlib.sha256(data).hexdigest()}
    started, advisories = now(), read_export(data)
    live = every(live_releases, {project for _, _, affected in advisories for project in affected})

    rows = defaultdict(list)  # project: [(advisory ID, aliases, live releases it lists)]
    for advisory, aliases, affected in advisories:
        for project, texts in affected.items():
            listed = set()
            for text in texts:
                try:
                    listed.add(Version(text))
                except InvalidVersion:
                    pass
            listed &= live[project].keys()
            if listed:
                rows[project].append((advisory, aliases, listed))

    def ask_all(wanted):
        answers = every(ask, {(p, live[p][v]) for p, versions in wanted.items() for v in versions})
        print(len(answers), "releases asked", flush=True)
        found = defaultdict(dict)
        for (project, text), answer in answers.items():
            found[project][text] = answer
        return found

    def absent(project, row, answers, version):
        reported = {i for ids in answers[project][live[project][version]][1] for i in ids}
        return not {row[0], *row[1]} & reported

    # Pass 1 asks about at least one release per advisory. Pass 2 asks again about the newest
    # release the advisory lists. Pass 3 adds the oldest and middle ones outside TensorFlow.
    chosen = {project: cover(row[2] for row in found) for project, found in rows.items()}
    first = ask_all(chosen)
    again = {(project, row[0]): newest(row[2]) for project, found in rows.items() for row in found
             if any(absent(project, row, first, v) for v in chosen[project] if v in row[2])}
    wanted = defaultdict(set)
    for (project, _), version in again.items():
        wanted[project].add(version)
    second = ask_all(wanted)
    wanted = defaultdict(set)
    for project, found in rows.items():
        still = [row for row in found if (project, row[0]) in again
                 and absent(project, row, second, again[project, row[0]])]
        if not project.startswith("tensorflow"):
            for ids, _ in merge([([row[0], *row[1]], []) for row in still]):
                versions = sorted(set().union(*(row[2] for row in still if row[0] in ids)))
                wanted[project] |= {versions[0], versions[len(versions) // 2], newest(versions)}
    third = ask_all(wanted)

    asked = {p: {v for v, text in live[p].items() if any(text in done.get(p, {}) for done in (first, second, third))}
             for p in rows}
    releases = {(project, row[0]): [live[project][v] for v in sorted(row[2] & asked[project])]
                for project, found in rows.items() for row in found}
    records = []
    for advisory, aliases, affected in advisories:
        packages = [{"name": p, "asked": releases.get((p, advisory), []),
                     "newest": live[p][again[p, advisory]] if (p, advisory) in again else None} for p in affected]
        if any(package["asked"] for package in packages):
            records.append({"id": advisory, "aliases": aliases, "packages": packages})
    snapshot = {"source": source, "started": started, "finished": now(), "records": records,
                "passes": [first, second, third]}
    args.output.write_bytes(gzip.compress(json.dumps(snapshot, separators=(",", ":")).encode(), mtime=0))
    print(len(records), "advisories saved,", args.output.stat().st_size, "bytes")


if __name__ == "__main__":
    sys.exit(main())
