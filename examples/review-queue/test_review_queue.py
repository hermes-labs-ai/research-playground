"""Check the notebook against an independent end-of-day queue calculation."""
import unittest

from review_queue import headline, late_arrivals, plan_week


class TestWeek(unittest.TestCase):
    def test_adapted_schedule(self):
        first = plan_week((2, 3, 7, 6, 2), 24, 6)
        second = plan_week(late_arrivals(20, 20), 24, 6)
        self.assertEqual((first["left"], second["left"]), (3, 0))
        message = headline(first, second)
        self.assertIn("steady week carries 3 tickets", message)
        self.assertIn("late week carries 0 tickets", message)

    def test_friday_extension(self):
        week = (0, 0, 0, 0, 20)
        for minutes, expected in [(0, 120), (30, 90), (32, 88), (120, 0)]:
            with self.subTest(minutes=minutes):
                self.assertEqual(plan_week(week, minutes, 6)["extra_minutes"], expected)

    def test_all_arrival_presets(self):
        for share in range(0, 101, 20):
            arrivals = late_arrivals(20, share)
            self.assertEqual(sum(arrivals), 20)
            self.assertEqual(arrivals[-1], share // 5)
            self.assertEqual(len(set(arrivals[:4])), 1)
            for minutes in (0, 1, 30, 32, 120):
                for duration in (1, 6, 15):
                    for start in (0, 3, 20):
                        plan = plan_week(arrivals, minutes, duration, start)
                        slots = minutes // duration
                        demand = [start + arrivals[0], *arrivals[1:]]
                        # A suffix cannot use slots from earlier shifts.
                        ends = [
                            max(sum(demand[j:i]) - slots * (i - j) for j in range(i + 1))
                            for i in range(1, 6)
                        ]
                        self.assertEqual([d["left"] for d in plan["days"]], ends)
                        self.assertEqual(plan["peak"], max(ends))
                        self.assertEqual(plan["left"], ends[-1])
                        self.assertEqual(plan["slack"], 5 * slots - sum(demand))
                        extra = max(0, ends[-1] * duration - minutes % duration)
                        self.assertEqual(plan["extra_minutes"], extra)
