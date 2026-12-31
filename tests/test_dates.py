"""python -m unittest discover tests"""
import pathlib
import sys
import unittest
from datetime import date, timedelta

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
import activity_graph as g

T = date(2026, 12, 31)


def days(*ago):
    return {T - timedelta(days=n): 1 for n in ago}


class Dates(unittest.TestCase):
    def test_bs_date(self):
        self.assertEqual(g.bs(T), (2083, "Poush", 16))

    def test_role_months(self):
        for ad, want in ((date(2025, 3, 15), (2081, "Chaitra")), (date(2024, 8, 15), (2081, "Shrawan")),
                         (date(2025, 4, 15), (2082, "Baishakh")), (date(2025, 9, 15), (2082, "Bhadra"))):
            self.assertEqual(g.bs(ad)[:2], want)

    def test_range(self):
        self.assertEqual(g.bs_range(date(2026, 12, 1), date(2026, 12, 30)), "Mangsir 15 – Poush 15, 2083")
        self.assertRegex(g.bs_range(date(2026, 4, 1), date(2026, 4, 20)), r"^Chaitra \d+, 2082 – Baishakh \d+, 2083$")


class Streak(unittest.TestCase):
    def test_today_counts(self):
        self.assertEqual(g.streaks(days(0, 1, 2), T)[0][0], 3)

    def test_empty_today_keeps_the_streak(self):
        self.assertEqual(g.streaks(days(1, 2), T)[0], (2, T - timedelta(days=2), T - timedelta(days=1)))

    def test_empty_yesterday_ends_it(self):
        current, longest = g.streaks(days(2, 3, 4), T)
        self.assertEqual((current[0], longest[0]), (0, 3))

    def test_no_contributions(self):
        self.assertEqual(g.streaks({}, T)[1][0], 0)
        self.assertIn("No streak yet", g.render_streak("x", {}, T))


if __name__ == "__main__":
    unittest.main()
