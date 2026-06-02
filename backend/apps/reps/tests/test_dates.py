import unittest
from datetime import date

from reps.core import dates


class AddMonthsTest(unittest.TestCase):
    def test_simple(self):
        self.assertEqual(dates.add_months(date(2025, 1, 10), 1), date(2025, 2, 10))

    def test_year_rollover(self):
        self.assertEqual(dates.add_months(date(2025, 11, 10), 3), date(2026, 2, 10))

    def test_clamps_short_month(self):
        # Due day 31 stepped into February clamps to the 28th (non-leap).
        self.assertEqual(
            dates.add_months(date(2025, 1, 31), 1, day_of_month=31), date(2025, 2, 28)
        )

    def test_clamps_leap_february(self):
        self.assertEqual(
            dates.add_months(date(2024, 1, 31), 1, day_of_month=31), date(2024, 2, 29)
        )


class ScheduleDatesTest(unittest.TestCase):
    def test_monthly_count_and_spacing(self):
        ds = dates.schedule_dates(date(2025, 2, 10), 29)
        self.assertEqual(len(ds), 29)
        self.assertEqual(ds[0], date(2025, 2, 10))
        self.assertEqual(ds[1], date(2025, 3, 10))
        self.assertEqual(ds[-1], date(2027, 6, 10))
        self.assertTrue(all(d.day == 10 for d in ds))

    def test_quarterly_step(self):
        ds = dates.schedule_dates(date(2025, 1, 15), 3, months_step=3)
        self.assertEqual(ds, [date(2025, 1, 15), date(2025, 4, 15), date(2025, 7, 15)])


class FormatTest(unittest.TestCase):
    def test_human_matches_reference(self):
        self.assertEqual(dates.format_human(date(2028, 9, 10)), "10-Sep-2028")

    def test_iso_roundtrip(self):
        d = date(2025, 6, 2)
        self.assertEqual(dates.from_iso(dates.to_iso(d)), d)


if __name__ == "__main__":
    unittest.main()
