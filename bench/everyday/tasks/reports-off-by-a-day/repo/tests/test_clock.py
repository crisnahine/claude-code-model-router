from datetime import date

from daybook import branches, clock
from daybook.errors import DaybookError

from .helpers import DataCase


class TradingDays(DataCase):
    def bounds(self, branch, day):
        return [clock.format_moment(m) for m in clock.bounds(branches.get(self.data, branch), day)]

    def day_of(self, branch, moment):
        return str(clock.day_of(branches.get(self.data, branch), clock.parse_moment(moment)))

    def test_midnight_to_midnight(self):
        self.assertEqual(self.bounds("phoenix", date(2026, 5, 4)), ["2026-05-04T07:00:00Z", "2026-05-05T07:00:00Z"])

    def test_summer_and_winter(self):
        self.assertEqual(self.bounds("leipzig", date(2026, 1, 14)), ["2026-01-14T03:00:00Z", "2026-01-15T03:00:00Z"])
        self.assertEqual(self.bounds("leipzig", date(2026, 7, 14)), ["2026-07-14T02:00:00Z", "2026-07-15T02:00:00Z"])

    def test_day_of_an_order_at_night(self):
        self.assertEqual(self.day_of("leipzig", "2026-07-15T01:59:59Z"), "2026-07-14")
        self.assertEqual(self.day_of("leipzig", "2026-07-15T02:00:00Z"), "2026-07-15")
        self.assertEqual(self.day_of("brooklyn", "2026-07-15T06:29:59Z"), "2026-07-14")
        self.assertEqual(self.day_of("brooklyn", "2026-07-15T06:30:00Z"), "2026-07-15")

    def test_days_of_a_month(self):
        days = clock.days_of_month(2026, 12)
        self.assertEqual((str(days[0]), str(days[-1]), len(days)), ("2026-12-01", "2026-12-31", 31))
        self.assertEqual(len(clock.days_of_month(2024, 2)), 29)


class Moments(DataCase):
    def test_there_and_back(self):
        self.assertEqual(clock.format_moment(clock.parse_moment("2026-10-24T17:20:41Z")), "2026-10-24T17:20:41Z")

    def test_what_is_no_moment(self):
        for text in ("2026-10-24", "2026-10-24T17:20:41", "2026-10-24T17:20:41+02:00", "2026-13-01T00:00:00Z"):
            with self.subTest(text), self.assertRaises(DaybookError):
                clock.parse_moment(text)
