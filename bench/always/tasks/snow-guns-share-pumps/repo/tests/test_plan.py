import copy
import unittest

from snowplant import plan
from snowplant.errors import PlanError
from snowplant.night import Run

SMALL = {"starts": "18:00", "ends": "06:00", "house": {"water": 100, "air": 50},
         "guns": {"G01": {"water": 30, "air": 9}, "G02": {"water": 20, "air": 9, "urgent": True}},
         "runs": [{"gun": "G01", "at": "18:30", "minutes": 90}, {"gun": "G02", "at": "01:15", "minutes": 60}],
         "pumps": [{"at": "20:00", "water": 60}]}


def changed(**new):
    data = copy.deepcopy(SMALL)
    data.update(new)
    return data


class Reading(unittest.TestCase):
    def test_times_go_past_midnight(self):
        found = plan.read(SMALL)
        self.assertEqual(found.runs, [Run("G01", 1800, 90), Run("G02", 26100, 60)])
        self.assertEqual((found.length, found.pumps), (720, [(7200, 60, None)]))

    def test_mistakes(self):
        for data in (changed(runs=[]), changed(starts="6 pm"), changed(runs=[{"gun": "G09", "at": "19:00", "minutes": 5}]),
                     changed(runs=[{"gun": "G01", "at": "07:00", "minutes": 5}]), changed(house={"water": 25, "air": 50}),
                     changed(runs=[{"gun": "G01", "at": "19:00", "minutes": 0}])):
            with self.assertRaises(PlanError):
                plan.read(data)


if __name__ == "__main__":
    unittest.main()
