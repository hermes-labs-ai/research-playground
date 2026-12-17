import unittest

from check import compare
from records import count, omit_one_zero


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
