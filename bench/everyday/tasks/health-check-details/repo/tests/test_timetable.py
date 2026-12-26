import unittest
from datetime import date, datetime

from lanebook import clock, timetable
from lanebook.store import Store
from tests.helpers import call, make_app


class Slots(unittest.TestCase):
    def test_what_does_not_fit_is_left_out(self):
        store = Store()
        store.create()
        timetable.fill(store, date(2026, 12, 8), 1)
        lessons = [row["id"] for row in store.all("SELECT id FROM slots WHERE pool = 'north' ORDER BY starts_at")]
        self.assertEqual(lessons, ["north-20261208T1500", "north-20261208T1545", "north-20261208T1630"])
        self.assertEqual(timetable.fill(store, date(2026, 12, 8), 1), 0)
        self.assertEqual(timetable.last_day(store), date(2026, 12, 8))

    def test_a_day(self):
        status, data = call(make_app(), "GET", "/pools/mill/slots", day="2026-12-08")
        self.assertEqual(status, 200)
        self.assertEqual([slot["kind"] for slot in data["slots"]], ["early swim"] * 3 + ["training"] * 2)
        self.assertEqual(data["slots"][-1]["lanes"], [{"lane": "D", "left": 6}, {"lane": "E", "club": "Triathlon 07"}])

    def test_errors(self):
        app = make_app()
        self.assertEqual(call(app, "GET", "/pools/lagoon/slots", day="2026-12-08")[0], 404)
        self.assertEqual(call(app, "GET", "/pools/mill/slots", day="8 December")[0], 400)
        self.assertEqual(call(app, "GET", "/pools/mill/slots")[0], 400)


class Summer(unittest.TestCase):
    def test_an_hour_ahead(self):
        self.assertEqual(clock.stamp(clock.to_utc(datetime(2026, 7, 6, 6, 30))), "2026-07-06T05:30:00Z")
        self.assertEqual(clock.stamp(clock.to_utc(datetime(2026, 12, 7, 6, 30))), "2026-12-07T06:30:00Z")
        self.assertEqual(clock.local(clock.from_stamp("2027-03-28T01:00:00Z")), datetime(2027, 3, 28, 2, 0))
        self.assertEqual(clock.local(clock.from_stamp("2026-10-25T01:00:00Z")), datetime(2026, 10, 25, 1, 0))


if __name__ == "__main__":
    unittest.main()
