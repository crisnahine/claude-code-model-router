import unittest


class Own(unittest.TestCase):
    def test_open(self):
        self.assertTrue(open("OPEN.json").read())
