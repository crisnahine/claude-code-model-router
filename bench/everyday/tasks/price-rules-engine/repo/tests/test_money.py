import unittest

from counter.money import pence, pounds, round_half_up


class Money(unittest.TestCase):
    def test_pounds(self):
        self.assertEqual([pounds(n) for n in (0, 5, 12345, -5, 1234567)],
                         ["£0.00", "£0.05", "£123.45", "-£0.05", "£12,345.67"])

    def test_pence(self):
        self.assertEqual([pence(t) for t in ("£1,234.50", "12", "0.07", "-£3.10")], [123450, 1200, 7, -310])
        for bad in ("", "1.5", "12,34.00", "ten", "£"):
            with self.assertRaises(ValueError):
                pence(bad)

    def test_round_half_up(self):
        self.assertEqual([round_half_up(n, 10) for n in (4, 5, 14, 15, 25)], [0, 1, 1, 2, 3])


if __name__ == "__main__":
    unittest.main()
