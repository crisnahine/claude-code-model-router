import json
import unittest
from datetime import date, datetime

from fellboard.opening import board, changes
from tests.helpers import DAY, Office


def lift(name, start, end, **more):
    return {"id": name, "name": name.title(), "from": start, "to": end, "down": False, "ride": 10, "first": "08:00", "last": "16:00",
            "gauge": None, "hold": None, **more}


def piste(name, start, end, **more):
    return {"id": name, "name": name.title(), "from": start, "to": end, "grade": "blue", "minutes": 15, "up_to": None, "zones": [], **more}


def area(lifts, pistes):
    return {"name": "Test", "valley": ["village"], "gauges": [{"id": "top", "name": "Top"}], "zones": [{"id": "gully", "name": "Gully"}],
            "lifts": lifts, "pistes": pistes}


ONE = area([lift("chair", "village", "hut", gauge="top", hold=15)], [piste("run", "hut", "village", up_to=3, zones=["gully"])])
READY = "07:00 checked chair\n07:00 opened run\n07:00 danger 2\n"


class Rules(unittest.TestCase):
    def office(self, data, log):
        self.asked = Office(self, data, {DAY: log})
        return self.asked

    def at(self, clock, data, log):
        """{id: the reason, or the last ride, or True for an open piste}"""
        office = self.office(data, log)
        entries = office.log.read(date(2027, 1, 16))
        found = board(office.area, entries, datetime.fromisoformat(f"{DAY}T{clock}"))
        return {one["id"]: one["reason"] or one.get("last_ride", True) for one in found["lifts"] + found["pistes"]}

    def reasons(self, log, *clocks):
        return [self.at(clock, ONE, log)["chair"] for clock in clocks]

    def test_hours(self):
        log = READY + "".join(f"{hour:02}:{minute:02} gust top 3\n" for hour in range(7, 17) for minute in range(0, 60, 10))
        self.assertEqual(self.reasons(log, "07:59", "08:00", "16:00", "16:01"), ["hours", "16:00", "16:00", "hours"])

    def test_a_check_after_the_repair(self):
        log = READY + "08:00 gust top 3\n08:01 fault chair\n08:02 checked chair\n08:03 repaired chair\n08:05 checked chair\n"
        self.assertEqual(self.reasons(log, "08:00", "08:02", "08:04", "08:05"), ["16:00", "fault", "check", "16:00"])

    def test_wind(self):
        gusts = {0: 14, 10: 15, 20: 12, 30: 11, 39: 11, 40: 11, 50: 14}
        log = READY + "".join(f"08:{minute:02} gust top {value}\n" for minute, value in gusts.items())
        self.assertEqual(self.reasons(log, "08:00", "08:10", "08:20", "08:39", "08:40", "08:50"), ["16:00", "wind", "wind", "wind", "16:00", "16:00"])

    def test_no_reading(self):
        self.assertEqual(self.reasons(READY + "08:00 gust top 3\n", "08:15", "08:16"), ["16:00", "gauge"])
        self.assertEqual(self.reasons(READY + "08:00 gust top 30\n", "08:30"), ["wind"])

    def test_pistes(self):
        base = "07:00 checked chair\n08:00 gust top 3\n"
        for log, reason in (("", "patrol"), ("07:00 opened run\n", "danger"), (READY + "07:30 danger 4\n", "danger"), (READY + "07:30 blast gully\n", "blasting"),
                            (READY + "07:30 blast gully\n07:31 blast gully\n07:32 safe gully\n", True), (READY + "07:30 winch run\n", "winch"),
                            (READY + "07:30 winch run\n07:40 winch-off run\n", True), (READY + "07:30 closed run\n", "patrol")):
            self.assertEqual(self.at("08:05", ONE, base + log)["run"], reason, log)

    def test_getting_there_and_home(self):
        data = area([lift("chair", "village", "hut"), lift("high", "hut", "peak"), lift("back", "bowl", "hut")],
                    [piste("run", "hut", "village"), piste("wall", "peak", "hut", grade="black"), piste("snow", "peak", "bowl")])
        log = "".join(f"07:00 checked {one}\n" for one in ("chair", "high", "back")) + "07:00 opened run\n07:00 opened wall\n07:00 opened snow\n"
        self.assertEqual(self.at("09:00", data, log), {"chair": "16:00", "high": "15:35", "back": "16:00", "run": True, "wall": True, "snow": True})
        self.assertEqual(self.at("09:00", data, log + "08:30 fault back\n"),
                         {"chair": "16:00", "high": "no-way-home", "back": "fault", "run": True, "wall": "cut-off", "snow": "cut-off"})
        self.assertEqual(self.at("15:36", data, log)["high"], "last-ride")
        self.assertEqual(self.at("15:36", data, log)["snow"], True)

    def test_a_lift_that_takes_people_down(self):
        data = area([lift("cabin", "village", "hut", down=True)], [piste("run", "hut", "village")])
        self.assertEqual(self.at("09:00", data, "07:00 checked cabin\n"), {"cabin": "15:50", "run": "patrol"})
        self.assertEqual(self.at("09:00", data, "07:00 checked cabin\n07:00 opened run\n"), {"cabin": "16:00", "run": True})

    def test_changes(self):
        office = self.office(ONE, READY + "08:10 gust top 3\n08:20 gust top 15\n08:30 fault chair\n")
        self.assertEqual(changes(office.area, office.log.read(date(2027, 1, 16)), date(2027, 1, 16)), [
            {"at": "08:10", "id": "chair", "open": True, "reason": None}, {"at": "08:10", "id": "run", "open": True, "reason": None},
            {"at": "08:20", "id": "chair", "open": False, "reason": "wind"}, {"at": "08:20", "id": "run", "open": False, "reason": "cut-off"}])
        self.assertEqual(office("changes", "--on", DAY)[1].splitlines()[2:], ["08:20 Chair closes, wind", "08:20 Run closes, can't be reached"])
        self.assertEqual(office("changes", "--on", "2027-01-18"), (0, "No changes"))

    def test_commands(self):
        office = self.office(ONE, READY + "08:00 gust top 3\n")
        self.assertEqual(office("opening", "--at", f"{DAY}T08:05"), (0, f"Test, {DAY} 08:05\nLifts\n  Chair: open, last ride 16:00\nPistes\n  Run (blue): open"))
        self.assertEqual(json.loads(office("opening", "--at", f"{DAY}T08:05", "--json")[1])["at"], f"{DAY}T08:05")
        self.assertEqual(office("add", "danger", "5", "--at", f"{DAY}T08:07"), (0, "08:07 avalanche danger 5"))
        self.assertEqual(office("add", "danger", "6")[0], 1)
        self.assertEqual(office("add", "winch", "chair")[0], 1)


if __name__ == "__main__":
    unittest.main()
