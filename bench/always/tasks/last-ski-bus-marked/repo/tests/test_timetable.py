import unittest
from datetime import date, datetime

from tests.helpers import ALL, stops, timetable

UP = {"line": "7", "stops": stops(("Village", 0), ("Mill", 6), ("Chair", 11)),
      "runs": [{"days": ALL, "starts": ["08:00"], "every": 20, "until": "09:10"},
               {"days": ["fri"], "starts": ["21:00", "24:10"], "ends": "Mill"},
               {"days": ["sun"], "starts": ["10:00"], "skips": ["Mill"]}]}
FRIDAY, SUNDAY = date(2027, 1, 15), date(2027, 1, 17)


def times(departures):
    return [f"{departure.at:%d %H:%M}" for departure in departures]


class Departures(unittest.TestCase):
    def test_every_and_until(self):
        self.assertEqual(times(timetable([UP]).departures("Village", SUNDAY)), ["17 08:00", "17 08:20", "17 08:40", "17 09:00", "17 10:00"])

    def test_after_midnight_is_the_day_before(self):
        self.assertEqual(times(timetable([UP]).departures("Village", FRIDAY))[-2:], ["15 21:00", "16 00:10"])

    def test_nobody_gets_on_where_a_bus_ends(self):
        self.assertEqual(timetable([UP]).departures("Chair", FRIDAY), [])
        self.assertEqual(times(timetable([UP]).departures("Mill", FRIDAY)), ["15 08:06", "15 08:26", "15 08:46", "15 09:06"])

    def test_a_stop_that_is_skipped(self):
        self.assertNotIn("17 10:06", times(timetable([UP]).departures("Mill", SUNDAY)))

    def test_the_destination_is_where_the_bus_ends(self):
        self.assertEqual({departure.to for departure in timetable([UP]).departures("Village", FRIDAY)}, {"Chair", "Mill"})

    def test_outside_the_season(self):
        self.assertEqual(timetable([UP]).departures("Village", date(2027, 4, 12)), [])

    def test_cancelled(self):
        table = timetable([UP], {"2027-01-15": [{"line": "7", "route": "Chair", "start": "24:10"}]})
        self.assertEqual([d.cancelled for d in table.departures("Village", FRIDAY)], [False] * 5 + [True])
        self.assertFalse(any(d.cancelled for d in table.departures("Village", SUNDAY)))


class After(unittest.TestCase):
    def test_buses_of_yesterday_and_of_tomorrow(self):
        table = timetable([UP])
        self.assertEqual(times(table.after("Village", datetime(2027, 1, 16, 0, 5), 3)), ["16 00:10", "16 08:00", "16 08:20"])
        self.assertEqual(times(table.after("Village", datetime(2027, 1, 16, 9, 1), 2)), ["17 08:00", "17 08:20"])

    def test_a_bus_that_leaves_right_now(self):
        self.assertEqual(times(timetable([UP]).after("Village", datetime(2027, 1, 17, 10, 0), 1)), ["17 10:00"])


if __name__ == "__main__":
    unittest.main()
