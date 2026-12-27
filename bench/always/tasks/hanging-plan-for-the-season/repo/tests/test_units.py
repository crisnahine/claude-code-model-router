import unittest

from flies.units import grams, in_kilograms


class UnitsTest(unittest.TestCase):
    def test_grams(self):
        self.assertEqual([grams("86.5"), grams(4.35), grams(0), grams("0.125")], [86500, 4350, 0, 125])

    def test_in_kilograms(self):
        self.assertEqual([in_kilograms(w) for w in (86500, 250000, 125, 0)], ["86.5 kg", "250 kg", "0.125 kg", "0 kg"])


if __name__ == "__main__":
    unittest.main()
