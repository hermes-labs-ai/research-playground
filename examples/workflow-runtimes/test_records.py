import unittest

from check import compare
from records import count, omit_one_zero, omit_row


def sample(seconds):
    return {
        "schemaVersion": "1.6",
        "workflow": {
            "specification": {"tasks": [{"id": x} for x in "abcd"]},
            "execution": {
                "tasks": [
                    {"id": key, "runtimeInSeconds": value}
                    for key, value in zip("cab", seconds)
                ]
            },
        },
    }


class TestRecordedZero(unittest.TestCase):
    def test_removing_a_positive_time_updates_only_the_copied_total(self):
        original = sample([0.62, 0.516, 0.388])
        execution = original["workflow"]["execution"]
        metric = "sumTaskRuntimesInSeconds"
        execution["metrics"] = {metric: 1.524, "other": 10}
        edited = omit_row(original, "c")
        self.assertEqual(execution["metrics"][metric], 1.524)
        self.assertEqual(edited["workflow"]["execution"]["metrics"], {metric: 0.904, "other": 10})
        self.assertEqual(
            compare(original, edited)["changes"],
            [{"id": "c", "before": 0.62, "after": None}],
        )

    def test_missing_row_cannot_be_omitted_twice(self):
        with self.assertRaises(ValueError):
            omit_row(sample([0, 1, 2]), "d")

    def test_only_first_zero_is_omitted(self):
        original = sample([0.25, 0, 0])
        key, edited = omit_one_zero(original)
        self.assertEqual(key, "a")
        self.assertEqual(count(original), (4, 3, 2))
        self.assertEqual(count(edited), (4, 2, 1))
        self.assertEqual(
            compare(original, edited)["changes"],
            [{"id": "a", "before": 0, "after": None}],
        )

    def test_no_zero_to_omit(self):
        with self.assertRaises(ValueError):
            omit_one_zero(sample([0.00001, 1, 2]))
