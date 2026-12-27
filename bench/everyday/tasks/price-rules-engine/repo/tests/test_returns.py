import unittest

from counter.returns import credit

LINE = {"sku": "HT-630", "quantity": 3, "gross": 4215, "discount": 315, "net": 3900}


class Returns(unittest.TestCase):
    def test_credit_by_age(self):
        self.assertEqual([credit(LINE, 1, days) for days in (0, 30, 31, 60, 61)], [1170, 1170, 650, 650, 0])

    def test_no_fee_when_the_fault_is_ours(self):
        self.assertEqual(credit(LINE, 2, 5, our_fault=True), 2600)

    def test_more_than_was_bought(self):
        with self.assertRaises(ValueError):
            credit(LINE, 4, 1)


if __name__ == "__main__":
    unittest.main()
