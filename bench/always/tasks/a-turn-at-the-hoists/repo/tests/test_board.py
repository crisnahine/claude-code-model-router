import unittest

from quaydesk import board


class Board(unittest.TestCase):
    def test_the_screen(self):
        status = {"hoists": [{"name": "north", "state": "lifting", "vessel": "SG-41", "turns": 3},
                             {"name": "mole", "state": "free", "vessel": None, "turns": 0},
                             {"name": "south", "state": "out", "vessel": None, "turns": 40}],
                  "line": ["SG-9", "SG-120", "SG-3"]}
        self.assertEqual(board.lines(status), ["north  SG-41", "mole   free", "south  out of order", "", "Next: SG-9, SG-120 and 1 more"])

    def test_nobody_waits(self):
        status = {"hoists": [{"name": "north", "state": "inspection", "vessel": None, "turns": 40}], "line": []}
        self.assertEqual(board.lines(status), ["north  inspection", "", "Nobody waits"])
