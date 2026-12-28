import json
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SAME = "these two reports list the same vulnerabilities"


def vuln(*ids, fixes=()):
    return {"id": ids[0], "aliases": list(ids[1:]), "fix_versions": list(fixes)}


def package(*vulns, name="demo", version="1.0"):
    return {"name": name, "version": version, "vulns": list(vulns)}


def report(*packages):
    return {"dependencies": list(packages), "fixes": []}


class Check(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def invoke(self, code, first, second, *messages, indent=None):
        paths = []
        for name, data in (("pypi.json", first), ("osv.json", second)):
            path = self.folder / name
            path.write_text(data if isinstance(data, str) else json.dumps(data, indent=indent), "utf-8")
            paths.append(path)
        return self.run_check(code, *paths, messages=messages)

    def run_check(self, code, *paths, messages=()):
        proc = subprocess.run([sys.executable, "-B", HERE / "check.py", *paths],
                              capture_output=True, text=True, timeout=30)
        output = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, code, output)
        self.assertNotIn("Traceback", output)
        self.assertEqual(SAME in output, code == 0, output)
        if code == 2:
            self.assertRegex(output, "Cannot compare|usage:")
        # A package name such as lxml-html-clean may contain one of these words.
        self.assertNotRegex(output.lower(), r"(?<![\w-])(safe|clean|secure)(?![\w-])")
        for text in messages:
            self.assertIn(text, output)
        return proc.stdout


class SavedReports(Check):
    counts = ("Only in the first report: 0", "Only in the second report: 104",
              "Packages where the first lists nothing and the second lists something: 39")

    def setUp(self):
        super().setUp()
        self.first, self.second = (json.loads((HERE / "samples" / name).read_text("utf-8"))
                                   for name in ("pypi.json", "osv.json"))

    def entries(self):
        return [found for data in (self.first, self.second)
                for item in data["dependencies"] for found in item["vulns"]]

    def check(self, **options):
        self.invoke(1, self.first, self.second, *self.counts, **options)

    def test_counts(self):
        self.check()

    def test_order_and_spacing(self):
        shuffle = random.Random(7).shuffle
        for data in (self.first, self.second):
            shuffle(data["dependencies"])
            for item in data["dependencies"]:
                shuffle(item["vulns"])
        for found in self.entries():
            shuffle(found["aliases"])
        self.check(indent=3)

    def test_each_kind_of_id_as_the_primary_one(self):
        for kind in ("GHSA", "PYSEC", "CVE"):
            with self.subTest(kind):
                for found in self.entries():
                    ids = sorted([found["id"], *found["aliases"]], key=lambda i: not i.startswith(kind))
                    found["id"], found["aliases"] = ids[0], ids[1:]
                self.check()

    def test_duplicate_entries(self):
        for data in (self.first, self.second):
            for item in data["dependencies"]:
                item["vulns"] *= 2
            data["dependencies"] *= 2
        self.check()

    def test_swapped_files_swap_the_counts(self):
        self.invoke(1, self.second, self.first, "Only in the first report: 104",
                    "Only in the second report: 0")


class Differences(Check):
    def test_names_what_only_one_report_lists(self):
        self.invoke(1, report(package(vuln("CVE-1"))),
                    report(package(vuln("GHSA-1", "CVE-1"), vuln("GHSA-2", "CVE-2", fixes=["1.10", "1.9"]))),
                    "demo 1.0", "CVE-2, GHSA-2", "1.10, 1.9")

    def test_no_listed_fix(self):
        self.invoke(1, report(package(vuln("CVE-1"))), report(package()), "demo 1.0", "none listed")

    def test_alias_linked_only_through_a_third_record(self):
        chain = report(package(vuln("GHSA-1", "CVE-1"), vuln("PYSEC-1", "OSV-1"), vuln("CVE-1", "OSV-1")))
        self.invoke(0, report(package(vuln("PYSEC-1"))), chain)
        self.invoke(1, report(package()), chain, "Only in the second report: 1")

    def test_shared_id_joins_two_cves(self):
        # The README states this limit: a report that lists only one of the two still matches.
        joined = report(package(vuln("CVE-1", "GHSA-1"), vuln("CVE-2", "GHSA-1")))
        self.invoke(0, report(package(vuln("CVE-1"))), joined)

    def test_same_id_in_another_package_does_not_count(self):
        self.invoke(1, report(package(vuln("CVE-1")), package(name="other")),
                    report(package(), package(vuln("CVE-1"), name="other")))

    def test_same_vulnerabilities(self):
        self.invoke(0, report(package(vuln("CVE-1", "GHSA-1"))), report(package(vuln("GHSA-1"))))

    def test_name_spelling(self):
        self.invoke(0, report(package(name="Demo_Pkg")), report(package(name="demo-pkg")))

    def test_two_empty_reports_say_what_that_means(self):
        self.invoke(0, report(package()), report(package()), "only that both listed nothing")

    def test_labels_are_the_readers_job(self):
        self.invoke(0, report(package()), report(package()), "does not record which service")


class CannotCompare(Check):
    def refuse(self, data, *messages):
        good = report(package())
        self.invoke(2, data, good, *messages)
        self.invoke(2, good, data, *messages)

    def test_package_lists_differ(self):
        self.refuse(report(package(), package(name="other")), "other 1.0")

    def test_versions_differ(self):
        self.refuse(report(package(version="1.1")), "demo 1.1")

    def test_skipped_dependency(self):
        self.refuse(report({"name": "demo", "skip_reason": "not found on PyPI"}), "skipped")
        self.refuse(report({**package(), "skip_reason": "not found on PyPI"}), "skipped")
        skipped = report(package(), {"name": "local", "skip_reason": "not found on PyPI"})
        self.invoke(2, skipped, skipped, "skipped")

    def test_no_dependencies(self):
        self.invoke(2, report(), report(), "no dependencies")

    def test_truncated(self):
        text = json.dumps(report(package(vuln("CVE-1"))))
        for size in (0, 1, len(text) // 2, len(text) - 1):
            with self.subTest(size):
                self.refuse(text[:size])

    def test_wrong_shape(self):
        for data in ([], "null", "NaN", [package()], {}, {"dependencies": {}}, {"dependencies": None},
                     report("demo"), report({}), report({"name": "demo", "version": "1.0"}),
                     report({**package(), "vulns": None}), report({**package(), "name": ""}),
                     report({**package(), "version": 1}), report(package("CVE-1")),
                     report(package({"id": "CVE-1"})), report(package(vuln(""))), report(package(vuln(1))),
                     report(package(vuln("CVE-\ud800"))),
                     report(package({**vuln("CVE-1"), "aliases": "GHSA-1"})),
                     report(package({**vuln("CVE-1"), "aliases": None})),
                     report(package({**vuln("CVE-1"), "aliases": [None]})),
                     report(package({**vuln("CVE-1"), "fix_versions": None}))):
            with self.subTest(data):
                self.refuse(data)

    def test_repeated_key(self):
        self.refuse('{"dependencies": [{"name": "demo", "version": "1.0", "vulns": '
                    '[{"id": "CVE-1", "aliases": [], "fix_versions": []}], "vulns": []}]}', "repeated")

    def test_missing_file(self):
        self.run_check(2, self.folder / "absent.json", self.folder / "absent.json")

    def test_not_text(self):
        path = self.folder / "binary.json"
        path.write_bytes(b"\xff\xfe\x00")
        self.run_check(2, path, HERE / "samples" / "osv.json")

    def test_one_file_given_twice(self):
        path = HERE / "samples" / "osv.json"
        self.run_check(2, path, path, messages=["same file"])

    def test_one_file_missing_from_the_command(self):
        self.run_check(2, HERE / "samples" / "osv.json")


if __name__ == "__main__":
    unittest.main()
