import unittest

from shop import price


class Price(unittest.TestCase):
    def test_small(self):
        self.assertEqual(price(40), 40)

    def test_large(self):
        self.assertEqual(price(120), 120)


if __name__ == "__main__":
    unittest.main()
