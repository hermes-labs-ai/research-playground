import io
import json
import tarfile
import unittest

from medians import REVISION, analyze, measure, summarize


def sample(*times):
    return {
        "schemaVersion": "1.6",
        "workflow": {
            "specification": {"tasks": [{"id": str(i)} for i in range(len(times))]},
            "execution": {"tasks": [
                {"id": str(i), "runtimeInSeconds": t}
                for i, t in enumerate(times) if t is not None
            ]},
        },
    }


class TestMedians(unittest.TestCase):
    def test_missing_is_not_zero(self):
        row = measure(sample(None, 0, 0, 7, 9))
        self.assertEqual(row, {
            "planned": 5, "recorded": 4, "zeros": 2,
            "median_seconds": 3.5, "positive_median_seconds": 8,
        })

    def test_unchanged_and_undefined_are_not_changes(self):
        result = summarize({
            "changed": measure(sample(0, 0, 2)),
            "tie": measure(sample(0, 1, 1)),
            "all_zero": measure(sample(0, 0)),
            "missing": measure(sample(None)),
            "positive": measure(sample(2)),
        })
        self.assertEqual(result["changed_medians"], 1)
        self.assertEqual(result["files_without_positive_times"], 2)
        self.assertEqual(result["files_with_zeros"], 3)
        self.assertIsNone(result["comparisons"]["all_zero"]["positive_median_seconds"])

    def test_reject_partial_or_repeated_archive(self):
        raw = json.dumps(sample(0, 1)).encode()
        for count, expected in [(1, "differs"), (2, "duplicate")]:
            with self.subTest(count=count):
                buf = io.BytesIO()
                with tarfile.open(fileobj=buf, mode="w:gz") as archive:
                    for _ in range(count):
                        entry = tarfile.TarInfo(f"WfInstances-{REVISION}/a.json")
                        entry.size = len(raw)
                        archive.addfile(entry, io.BytesIO(raw))
                buf.seek(0)
                with self.assertRaisesRegex(ValueError, expected):
                    analyze(buf)
