import unittest

from check import compare


def document(*rows):
    return {
        "schemaVersion": "1.6",
        "workflow": {
            "specification": {"tasks": [{"id": "a"}, {"id": "b"}]},
            "execution": {
                "tasks": [{"id": key, "runtimeInSeconds": value} for key, value in rows]
            },
        },
    }


class TestRuntimeCoverage(unittest.TestCase):
    def test_missing_becomes_zero(self):
        result = compare(document(("a", 0.5)), document(("a", 0.5), ("b", 0)))
        self.assertEqual(
            result,
            {
                "planned": 2,
                "source_rows": 1,
                "export_rows": 2,
                "changes": [{"id": "b", "before": None, "after": 0}],
            },
        )

    def test_observed_zero_survives_reordering(self):
        source = document(("a", 0.5), ("b", 0))
        self.assertEqual(compare(source, document(("b", 0), ("a", 0.5)))["changes"], [])

    def test_equal_counts_and_totals_can_hide_substitution(self):
        result = compare(document(("a", 0.5)), document(("b", 0.5)))
        self.assertEqual(
            result["changes"],
            [
                {"id": "a", "before": 0.5, "after": None},
                {"id": "b", "before": None, "after": 0.5},
            ],
        )

    def test_changed_runtime(self):
        result = compare(document(("a", 0.5)), document(("a", 1)))
        self.assertEqual(result["changes"], [{"id": "a", "before": 0.5, "after": 1}])

    def test_incomparable_inputs(self):
        source = document(("a", 0))
        changed = document(("a", 0))
        changed["workflow"]["specification"]["tasks"][1]["id"] = "c"
        for bad in (
            changed,
            document(("b", 0), ("b", 1)),
            document(("c", 0)),
            document(("a", None)),
            document(("a", False)),
            document(("a", -1)),
        ):
            with self.assertRaises(ValueError):
                compare(source, bad)
