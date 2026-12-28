import contextlib
import gzip
import importlib.util
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock


def advisory(name, *packages, aliases=(), **extra):
    affected = [{"package": {"ecosystem": "PyPI", "name": p}, "versions": versions} for p, versions in packages]
    return {"id": name, "aliases": list(aliases), "affected": affected, "details": "prose", **extra}


@unittest.skipUnless(importlib.util.find_spec("packaging"), "capture.py needs packaging")
class Capture(unittest.TestCase):
    releases = {"one": ["1.0", "1.1", "1.2", "1.10", "2.0rc1"], "two": ["1.0"]}
    advisories = [
        advisory("GHSA-1", ("One", ["1.0", "1.1", "1.2", "1.10", "2.0rc1", "9.9"]), ("two", ["1.0"]),
                 aliases=["CVE-1"]),
        advisory("GHSA-2", ("two", ["1.0"])),
        advisory("GHSA-3", ("two", ["7.0"])),
        advisory("GHSA-4", ("two", ["1.0"]), withdrawn="2026-01-01T00:00:00Z"),
        advisory("MAL-1", ("two", ["1.0"])),
    ]

    def fetch(self, url):
        """Answer like PyPI: package two reports GHSA-2, and nothing reports GHSA-1."""
        parts = url.split("/")[4:-1]
        if len(parts) == 1:
            return json.dumps({"releases": {v: ["file"] for v in self.releases[parts[0]]} | {"0.1": []}}), None
        vulns = [{"id": "GHSA-2", "aliases": [], "details": "prose"}] if parts[0] == "two" else []
        return json.dumps({"vulnerabilities": vulns}), None

    def test_three_rounds(self):
        import capture

        with tempfile.TemporaryDirectory() as folder:
            export, output = Path(folder) / "all.zip", Path(folder) / "snapshot.json.gz"
            with zipfile.ZipFile(export, "w") as z:
                for record in self.advisories:
                    z.writestr(record["id"] + ".json", json.dumps(record))
            with (mock.patch.object(capture, "fetch", self.fetch), contextlib.redirect_stdout(io.StringIO()),
                  mock.patch("sys.argv", ["capture.py", str(output), "--export", str(export)])):
                capture.main()
            text = gzip.decompress(output.read_bytes()).decode()
        self.assertNotIn("prose", text)
        snapshot = json.loads(text)
        self.assertEqual([r["id"] for r in snapshot["records"]], ["GHSA-1", "GHSA-2"])
        one, two = snapshot["records"][0]["packages"]
        self.assertEqual((one["name"], one["newest"]), ("one", "1.10"))
        self.assertEqual((two["name"], two["newest"], two["asked"]), ("two", "1.0", ["1.0"]))
        second, third = snapshot["passes"][1:]
        self.assertEqual({name: list(found) for name, found in second.items()}, {"one": ["1.10"], "two": ["1.0"]})
        self.assertEqual(set(third["one"]), {"1.0", "1.2", "1.10"})
        self.assertEqual(second["two"]["1.0"][1], [["GHSA-2"]])


if __name__ == "__main__":
    unittest.main()
