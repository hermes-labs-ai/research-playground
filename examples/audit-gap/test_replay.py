import gzip
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(*args):
    proc = subprocess.run([sys.executable, "-B", HERE / "replay.py", *args], capture_output=True, text=True, timeout=60)
    return proc.returncode, proc.stdout + proc.stderr


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.snapshot = gzip.decompress((HERE / "snapshot.json.gz").read_bytes())

    def changed(self, edit=None, raw=None):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "snapshot.json.gz"
            if edit:
                data = json.loads(self.snapshot)
                edit(data)
                raw = gzip.compress(json.dumps(data).encode())
            path.write_bytes(raw)
            return run("--snapshot", path)

    def test_reproduces(self):
        code, output = run()
        self.assertEqual(code, 0, output)
        self.assertIn("REPRODUCED", output)

    def test_says_how_pypi_returned_the_github_id(self):
        _, output = run()
        for row in (r"GHSA record returned for the first of several packages +601 of 605",
                    r"GHSA record returned for a later package +1 of 1073",
                    r"GHSA ID only as an alias of a PyPA record +1030"):
            self.assertRegex(output, row)

    def test_counts_the_tensorflow_releases_the_readme_names(self):
        _, output = run()
        self.assertRegex(output, r"newest affected release is 2\.5\.0 +114")
        self.assertRegex(output, r"newest affected release is 2\.7\.0 +110")

    def test_spacing_does_not_matter(self):
        code, output = self.changed(lambda data: None)
        self.assertEqual(code, 0, output)

    def test_one_changed_record(self):
        def drop_record(data):
            data["records"].pop()

        def rename_alias(data):
            next(r for r in data["records"] if r["aliases"])["aliases"][0] = "CVE-0"

        def drop_answer(data):
            next(ids for releases in data["passes"][0].values() for _, ids in releases.values() if ids).pop()

        for edit in (drop_record, rename_alias, drop_answer):
            with self.subTest(edit.__name__):
                code, output = self.changed(edit)
                self.assertEqual(code, 1, output)
                self.assertIn("NOT REPRODUCED", output)

    def test_could_not_run(self):
        for raw in (b"", b"text", gzip.compress(b"{"), gzip.compress(b"[]"), gzip.compress(b"{}"),
                    (HERE / "snapshot.json.gz").read_bytes()[:-20]):
            with self.subTest(raw[:20]):
                code, output = self.changed(raw=raw)
                self.assertEqual(code, 2, output)
                self.assertIn("Could not run", output)
                self.assertNotIn("Traceback", output)
        self.assertIn("Could not run", run("--snapshot", HERE / "absent.gz")[1])

    def test_readme_shows_this_output(self):
        block = re.search(r"```text\n(captured.*?)```", (HERE / "README.md").read_text("utf-8"), re.DOTALL)
        self.assertEqual(block[1].strip(), run()[1].strip())


if __name__ == "__main__":
    unittest.main()
