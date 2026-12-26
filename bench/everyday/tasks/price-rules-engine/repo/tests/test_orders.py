import unittest
from pathlib import Path

from counter import orders
from counter.errors import OrderError


class Orders(unittest.TestCase):
    def test_lines_from_a_spreadsheet(self):
        self.assertEqual(orders.lines_from_csv("Code,Qty\nab-101,3\n\nFX-301 , 250\n"),
                         [{"sku": "AB-101", "quantity": 3}, {"sku": "FX-301", "quantity": 250}])

    def test_a_row_that_makes_no_sense(self):
        for text in ("AB-101\n", "AB-101,three\n", "AB-101,1,2\n"):
            with self.assertRaises(OrderError):
                orders.lines_from_csv(text)

    def test_quantities(self):
        self.assertEqual(orders.check_lines({"lines": [{"sku": "AB-101", "quantity": 2}]}), [("AB-101", 2)])
        for quantity in (0, -1, 1.0, "3", None, True):
            with self.assertRaises(OrderError):
                orders.check_lines({"lines": [{"sku": "AB-101", "quantity": quantity}]})


if __name__ == "__main__":
    unittest.main()
