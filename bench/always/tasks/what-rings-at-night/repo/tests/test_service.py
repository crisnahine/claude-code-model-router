import unittest
from datetime import datetime, timedelta

from coldwatch import calls, rules
from coldwatch.service import Service

ROOMS = [{"room": "K1", "kind": "store", "goods": "cheese", "state": "in use"}, {"room": "K2", "kind": "store", "goods": "cheese", "state": "out of use"}]
PEOPLE = [{"name": name, "group": group, "extension": number, "turn": turn, "state": state} for name, group, number, turn, state in (
    ("a", "duty", "1", "2", "here"), ("b", "duty", "2", "1", "here"), ("c", "duty", "3", "3", "away"), ("d", "duty", "4", "10", "here"),
    ("b", "tanks", "2", "1", "here"))]
FILE = """
[rule warm]
rooms = K*
measure = temperature
level = {level}
above = 7
for = 5m
tell = office
tell off hours = duty tanks
again = 20m
"""


class OneNight(unittest.TestCase):
    def told(self, start, minutes, value=8, level="alarm"):
        told = []
        self.service = Service(rules.parse(FILE.format(level=level)), ROOMS, PEOPLE, lambda groups, room, rule: told.append((at, "mail", *groups)),
                               lambda numbers, room, rule: told.append((at, room, *numbers)))
        for at in range(minutes):
            self.service.minute(start + timedelta(minutes=at), {("K1", "temperature"): value, ("K2", "temperature"): value})
        return told

    def test_it_rings_at_night(self):
        self.assertEqual(self.told(datetime(2026, 12, 6, 23), 60), [(5, "K1", "2"), (25, "K1", "2", "1"), (45, "K1", "2", "1", "4")])

    def test_by_day_there_are_mails(self):
        self.assertEqual(self.told(datetime(2026, 12, 7, 10), 30), [(5, "mail", "office"), (25, "mail", "office")])

    def test_a_warning_is_a_mail(self):
        self.assertEqual(self.told(datetime(2026, 12, 6, 23), 20, level="warning"), [(5, "mail", "duty", "tanks")])

    def test_the_limit_itself_is_fine(self):
        self.assertEqual(self.told(datetime(2026, 12, 6, 23), 60, value=7), [])

    def test_somebody_confirms(self):
        told = self.told(datetime(2026, 12, 6, 23), 10)
        self.service.confirm("K1")
        for at in range(10, 60):
            self.service.minute(datetime(2026, 12, 6, 23, at), {("K1", "temperature"): 9})
        self.assertEqual(len(told), 1)

    def test_those_who_are_here_by_their_turn(self):
        self.assertEqual([person["name"] for person in calls.of_group(PEOPLE, "duty")], ["b", "a", "d"])
