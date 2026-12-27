import json
import unittest
from datetime import date

from tests.helpers import ALL, output, stops, timetable

FRIDAY = date(2027, 1, 15)
HOME = {"line": "7", "stops": stops(("Chair", 0), ("Mill", 6), ("Village", 11)),
        "runs": [{"days": ALL, "starts": ["16:00", "17:00"]}, {"days": ["fri"], "starts": ["18:00"], "ends": "Mill"},
                 {"days": ["fri"], "starts": ["24:10"]}]}


def last(table, stop, day=FRIDAY):
    return [f"{one.at:%H:%M}" for one in table.departures(stop, day) if one.last]


class LastBus(unittest.TestCase):
    def test_one_for_each_destination(self):
        self.assertEqual(last(timetable([HOME]), "Chair"), ["18:00", "00:10"])

    def test_after_midnight_it_is_still_that_day(self):
        self.assertEqual(last(timetable([HOME]), "Mill"), ["00:16"])
        self.assertEqual(last(timetable([HOME]), "Mill", date(2027, 1, 16)), ["17:06"])

    def test_two_routes_to_the_same_place(self):
        other = {"line": "7", "stops": stops(("Chair", 0), ("Village", 9)), "runs": [{"days": ALL, "starts": ["24:30"]}]}
        self.assertEqual(last(timetable([HOME, other]), "Chair"), ["18:00", "00:30"])

    def test_a_cancelled_bus_does_not_count(self):
        changes = {"2027-01-15": [{"line": "7", "route": "Village", "start": "24:10"}]}
        self.assertEqual(last(timetable([HOME], changes), "Mill"), ["17:06"])

    def test_output(self):
        ask = ["next", "Church Square", "--at", "2027-01-15T23:00", "--count", "3"]
        lines = output(*ask)[1].splitlines()
        self.assertEqual([line.endswith(" - last bus") for line in lines], [True, False, False])
        self.assertEqual([one["last"] for one in json.loads(output(*ask, "--json")[1])["departures"]], [True, False, False])

    def test_more_than_the_list_shows(self):
        self.assertNotIn("last bus", output("next", "Church Square", "--at", "2027-01-15T10:00")[1])


if __name__ == "__main__":
    unittest.main()
