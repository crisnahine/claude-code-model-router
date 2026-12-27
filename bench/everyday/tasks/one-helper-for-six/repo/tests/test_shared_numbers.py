import unittest

from cairn.shared.numbers import duration, kilometres, plural


class Numbers(unittest.TestCase):
    def test_kilometres(self):
        self.assertEqual([kilometres(value) for value in (12.4, 12, 10.0)], ["12.4 km", "12 km", "10 km"])

    def test_duration(self):
        self.assertEqual([duration(value) for value in (200, 60, 50, 0)], ["3 h 20 min", "1 h", "50 min", "0 min"])

    def test_plural(self):
        self.assertEqual([plural(count, "walk") for count in (0, 1, 2)], ["0 walks", "1 walk", "2 walks"])
