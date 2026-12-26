import unittest

from tollbook import money


class Divide(unittest.TestCase):
    def test_nearest_cent(self):
        self.assertEqual([money.divide(n, 3) for n in (0, 1, 2, 3, 4, 5)], [0, 0, 1, 1, 1, 2])
        self.assertEqual(money.divide(25, 2), 13)
        self.assertEqual(money.divide(-10, 3), -3)
        self.assertEqual(money.divide(-11, 3), -4)

    def test_by_zero(self):
        with self.assertRaises(ValueError):
            money.divide(1, 0)


class Split(unittest.TestCase):
    def test_adds_up(self):
        for total in (0, 1, 99, 100, 101, 12345, -100, -101):
            for weights in ([1], [1, 1, 1], [5, 3, 1], [0, 2, 7]):
                self.assertEqual(sum(money.split(total, weights)), total)

    def test_left_over_goes_to_the_largest_remainder(self):
        self.assertEqual(money.split(100, [1, 1, 1]), [34, 33, 33])
        self.assertEqual(money.split(101, [5, 3, 1]), [56, 34, 11])
        self.assertEqual(money.split(-101, [5, 3, 1]), [-56, -34, -11])

    def test_weights(self):
        for weights in ([0, 0], [2, -1]):
            with self.assertRaises(ValueError):
                money.split(10, weights)


class Show(unittest.TestCase):
    def test_show(self):
        self.assertEqual(money.show(123456, "USD"), "$1,234.56")
        self.assertEqual(money.show(-5, "GBP"), "-\u00a30.05")
        self.assertEqual(money.show(700, "EUR"), "\u20ac7.00")

    def test_plain(self):
        self.assertEqual([money.plain(n) for n in (123456, -5, 0)], ["1234.56", "-0.05", "0.00"])


if __name__ == "__main__":
    unittest.main()
