import json
import unittest

from tests.helpers import output


class Next(unittest.TestCase):
    def test_text(self):
        code, text = output("next", "Church Square", "--at", "2027-01-15T12:15", "--count", "4")
        self.assertEqual(code, 0)
        self.assertEqual([line[:34].rstrip() for line in text.splitlines()], [
            "12:18  1    Varn Gondola", "12:25  1    Old Bridge", "12:25  2    Birkhaus Chair", "12:40  2    Railway Station"])
        self.assertIn("cancelled", text.splitlines()[0])
        self.assertIn("in 10 min", text.splitlines()[1])

    def test_nothing_left(self):
        self.assertEqual(output("next", "Ice Rink", "--at", "2027-04-11T20:00"), (0, "No more buses\n"))

    def test_json(self):
        _, text = output("next", "School", "--at", "2027-01-15T08:00", "--count", "1", "--json")
        data = json.loads(text)
        self.assertEqual((data["stop"], data["at"]), ("School", "2027-01-15T08:00"))
        self.assertEqual({key: data["departures"][0][key] for key in ("time", "line", "to", "cancelled")},
                         {"time": "2027-01-15T08:19", "line": "3", "to": "Varn Gondola", "cancelled": False})

    def test_no_such_stop(self):
        self.assertEqual(output("next", "Nowhere"), (2, ""))


class Day(unittest.TestCase):
    def test_poster(self):
        _, text = output("day", "Ice Rink", "--date", "2027-01-16")
        self.assertEqual(text.split("\n\n")[1].splitlines()[0], "Line 2 to Railway Station")

    def test_json(self):
        data = json.loads(output("day", "School", "--date", "2027-01-16", "--json")[1])
        self.assertEqual(data["date"], "2027-01-16")
        self.assertEqual(data["departures"][-1], {"time": "2027-01-17T00:50", "line": "3", "to": "Church Square", "cancelled": False})


if __name__ == "__main__":
    unittest.main()
