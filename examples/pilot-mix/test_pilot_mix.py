import unittest
from fractions import Fraction as F

from pilot_mix import app, change, compare, render

DEFAULT = [18, 2, 48, 32, 68, 12, 11, 9]


class TestMix(unittest.TestCase):
    def test_notebook_inputs_and_reversal(self):
        _, definitions = app.run()
        self.assertEqual(definitions["counts"].value, DEFAULT)
        lookup, review, raw, adjusted = compare(DEFAULT)
        self.assertEqual(lookup, (F(9, 10), F(17, 20)))
        self.assertEqual(review, (F(3, 5), F(11, 20)))
        self.assertEqual(raw, (F(66, 100), F(79, 100)))
        self.assertEqual(adjusted, (raw[0], F(17 + 44, 100)))
        self.assertIn("reverses", render(DEFAULT))

    def test_reclassify_two_resolutions(self):
        adjusted = compare(DEFAULT[:6] + [13, 7])[-1]
        self.assertEqual(adjusted, (F(66, 100), F(69, 100)))

    def test_same_mix_different_total(self):
        cases = [1, 2, 3, 1, 5, 1, 2, 6]
        self.assertEqual(compare(cases)[2], compare(cases)[3])

    def test_missing_group_is_not_zero_success(self):
        for index in range(0, 8, 2):
            counts = DEFAULT.copy()
            counts[index : index + 2] = [0, 0]
            self.assertIn("paused", render(counts))
        self.assertEqual(compare([0, 1, 0, 2, 1, 0, 2, 0])[-1], (0, 1))

    def test_reject_bad_counts(self):
        for values in (
            DEFAULT[:-1],
            DEFAULT + [2],
            *([x] + DEFAULT[1:] for x in (True, -1, 1.5, None)),
        ):
            with self.assertRaises(ValueError):
                compare(values)

    def test_round_after_comparison(self):
        self.assertEqual(change(F(0)), "0")
        self.assertEqual(change(F(1, 5000)), "up <0.1")
        self.assertEqual(change(F(-1, 5000)), "down <0.1")
        self.assertIn("No change", render([1] * 8))
