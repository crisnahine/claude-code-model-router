import unittest
from pathlib import Path

from coldwatch import calls, rooms, rules

TOP = Path(__file__).resolve().parent.parent


class OurFiles(unittest.TestCase):
    def test_every_room_that_is_named_is_in_the_register(self):
        register = {row["room"] for row in rooms.read(TOP / "rooms.csv")}
        for rule in rules.read(TOP / "alarms.ini"):
            for pattern in rule.rooms:
                name = pattern.lstrip("!")
                self.assertTrue("*" in name or name in register, f"{rule.name}: {name}")

    def test_every_group_has_somebody(self):
        people = calls.read_people(TOP / "people.csv")
        for group in rules.GROUPS:
            self.assertTrue(calls.of_group(people, group), group)
