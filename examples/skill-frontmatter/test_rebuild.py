"""Check the sample selection rule offline on a tiny synthetic table."""

from contextlib import closing, redirect_stderr
from io import StringIO
from pathlib import Path
import sqlite3
import tempfile
import unittest

import rebuild

# Two files, unsorted. "b" and "c" have copies in both files; "c" is the last
# selected hash when three contents are taken, so all three of its copies count.
FILES = (
    [("d", "SKILL.md", 1), ("c", "SKILL.md", 1), ("a", "SKILL.md", 1), ("b", "skill.md", 0)],
    [("c", "copy-SKILL.md", 0), ("e", "SKILL.md", 1), ("b", "SKILL.md", 1), ("c", "SKILL.md", 0)],
)


class SelectionTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.connection = rebuild.connect()
        self.addCleanup(self.connection.close)
        self.files = []
        for number, rows in enumerate(FILES):
            path = str(Path(temporary.name) / f"part-{number}.parquet")
            self.connection.execute(f"CREATE TABLE part{number} (file_sha TEXT, filename TEXT, "
                                    "location_class TEXT, dedup_primary INT, content_fetched INT, "
                                    "content_sha_ok INT, content TEXT)")
            self.connection.executemany(
                f"INSERT INTO part{number} VALUES (?, ?, 'canonical', ?, ?, 1, ?)",
                [(sha, name, primary, primary, sha * 3 if primary else None) for sha, name, primary in rows])
            self.connection.execute(f"COPY part{number} TO '{path}' (FORMAT parquet)")
            self.files.append(path)

    def sample(self, contents):
        cutoff, occurrences = rebuild.select_sample(self.connection, self.files, contents)
        with closing(sqlite3.connect(":memory:")) as database:
            with redirect_stderr(StringIO()):
                rebuild.copy_sample(self.connection, self.files, cutoff, database)
            rows = database.execute(
                "SELECT file_sha, filename, content FROM artifacts ORDER BY 1, 2, 3").fetchall()
        self.assertEqual(occurrences, len(rows))
        return cutoff, rows

    def test_lowest_hashes_with_every_occurrence(self):
        self.assertEqual(self.sample(3), ("c", [
            ("a", "SKILL.md", "aaa"),
            ("b", "SKILL.md", "bbb"), ("b", "skill.md", None),
            ("c", "SKILL.md", None), ("c", "SKILL.md", "ccc"), ("c", "copy-SKILL.md", None),
        ]))

    def test_cutoff_follows_the_requested_size(self):
        self.assertEqual([self.sample(size)[0] for size in range(1, 6)], list("abcde"))

    def test_too_few_contents_stops(self):
        with self.assertRaisesRegex(SystemExit, "Expected 6 distinct contents, found 5"):
            rebuild.select_sample(self.connection, self.files, 6)


if __name__ == "__main__":
    unittest.main()
