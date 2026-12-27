import unittest

from coldwatch import rules

FILE = """
[defaults]
for = 10m
tell = office

[rule warm]
rooms = A* !A3
measure = temperature
level = alarm
above = 4
again = 1h30m

[rule warm in A2]
rooms = A2
measure = temperature
level = alarm
above = 6.5
tell = duty office
tell off hours = duty

[rule not in A4]
rooms = A4
measure = temperature
level = alarm
above = 0
off = yes
"""


class Rules(unittest.TestCase):
    def setUp(self):
        self.rules = rules.parse(FILE)

    def held(self, room):
        return rules.for_room(self.rules, room).get(("temperature", "alarm", "above"))

    def test_a_rule_with_defaults(self):
        self.assertEqual(self.held("A1")[4:10], ("above", 4.0, 10, ("office",), ("office",), 90))

    def test_the_last_one_holds_as_a_whole(self):
        self.assertEqual(self.held("A2")[4:10], ("above", 6.5, 10, ("duty", "office"), ("duty",), None))

    def test_rooms_that_are_left_out(self):
        self.assertIsNone(self.held("A3"))
        self.assertIsNone(self.held("A4"))
        self.assertIsNone(self.held("B1"))

    def test_what_is_wrong(self):
        for text, reason in (("[rule x]\nrooms = A\nmeasure = noise\nlevel = alarm\nabove = 1", "measure is noise"),
                             ("[rule x]\nrooms = A\nmeasure = door\nlevel = alarm\ntell = duty", "one of above and below"),
                             ("[rule x]\nrooms = A\nmeasure = door\nlevel = alarm\nabove = 0\ntell = cook", "no group cook"),
                             ("[rule x]\nrooms = A\nmeasure = door\nlevel = alarm\nabove = 0\ntell = duty\nfor = 5", "is no time"),
                             ("[rules]\n", "nobody knows")):
            with self.subTest(reason), self.assertRaisesRegex(rules.FileError, reason):
                rules.parse(text)
