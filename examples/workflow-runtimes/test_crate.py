import csv
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

from build_crate import HERE, SOURCES, build, entry
from check_times import FILES, check


class TimingCrate(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        with ZipFile(HERE / "workflow-time.crate.zip") as archive:
            self.assertCountEqual(archive.namelist(), [*FILES, "ro-crate-metadata.json"])
            for name in archive.namelist():
                (self.folder / name).write_bytes(archive.read(name))

    def test_platform_independent_zip_headers(self):
        info = ZipInfo("times.csv")
        info.create_system = 0  # Native Windows default
        with patch("build_crate.ZipInfo", return_value=info):
            self.assertEqual(entry("times.csv").create_system, 3)

    def test_offline(self):
        self.assertEqual(check(self.folder), [
            ("Sarek", 26, 15, 0, 11, 30, 518),
            ("ViralRecon", 203, 60, 1, 143, 1, 4309),
        ])
        self.assertEqual((self.folder / "check_times.py").read_bytes(),
                         (HERE / "check_times.py").read_bytes().replace(b"\r\n", b"\n"))
        metadata = (self.folder / "ro-crate-metadata.json").read_text(encoding="utf-8")
        for digest in SOURCES.values():
            self.assertIn(digest, metadata)

    def test_changed_file(self):
        (self.folder / "worksheet.html").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "worksheet.html"):
            check(self.folder)

    def rewrite(self, run, replacement=None):
        table = self.folder / "times.csv"
        with table.open(encoding="utf-8", newline="") as file:
            rows = list(csv.reader(file))
        index = next(i for i, row in enumerate(rows)
                     if row[0] == run and float(row[1]) == 0)
        if replacement is None:
            del rows[index]
        else:
            rows[index][1] = replacement
        with table.open("w", encoding="utf-8", newline="") as file:
            csv.writer(file).writerows(rows)
        path = self.folder / "ro-crate-metadata.json"
        metadata = json.loads(path.read_bytes())
        entry = next(item for item in metadata["@graph"] if item["@id"] == table.name)
        entry["sha256"] = hashlib.sha256(table.read_bytes()).hexdigest()
        entry["contentSize"] = str(table.stat().st_size)
        path.write_text(json.dumps(metadata), encoding="utf-8")

    def test_invalid_duration_with_updated_digest(self):
        original = (self.folder / "times.csv").read_bytes()
        for invalid in ("-1", "NaN", "Infinity"):
            with self.subTest(invalid=invalid):
                (self.folder / "times.csv").write_bytes(original)
                self.rewrite("Sarek", invalid)
                with self.assertRaisesRegex(ValueError, "nonnegative"):
                    check(self.folder)

    def test_lost_zero_even_when_median_is_unchanged(self):
        self.rewrite("ViralRecon")
        with self.assertRaisesRegex(ValueError, "comparison changed"):
            check(self.folder)

    def test_wrong_source(self):
        (self.folder / "sarek-dirt02-001.json").write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "source digest mismatch"):
            build(self.folder, self.folder / "output.zip")
