import unittest

from counter.errors import StockError
from counter.stock import Item, promise, read_stock, reorder


class Stock(unittest.TestCase):
    def test_the_file_reads(self):
        items = read_stock()
        self.assertGreater(len(items), 100)
        self.assertTrue(all(item.pack >= 1 for item in items.values()))

    def test_an_order_is_booked_whole_or_not_at_all(self):
        items = {"A": Item("A", 10, 2, 5, 5), "B": Item("B", 3, 0, 2, 1)}
        with self.assertRaises(StockError):
            promise(items, [{"sku": "A", "quantity": 4}, {"sku": "B", "quantity": 2}, {"sku": "B", "quantity": 2}])
        self.assertEqual((items["A"].promised, items["B"].promised), (2, 0))
        promise(items, [{"sku": "A", "quantity": 4}, {"sku": "B", "quantity": 3}])
        self.assertEqual((items["A"].free, items["B"].free), (4, 0))

    def test_reorder_in_whole_packs(self):
        items = {"A": Item("A", 10, 6, 5, 4), "B": Item("B", 9, 0, 5, 4)}
        self.assertEqual(reorder(items), [("A", 8)])


if __name__ == "__main__":
    unittest.main()
