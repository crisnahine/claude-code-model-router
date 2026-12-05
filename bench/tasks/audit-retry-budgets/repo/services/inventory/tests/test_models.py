"""Tests for the records."""
import unittest

from inventory.models import Stock, Transfer


class StockTest(unittest.TestCase):
    def test_round_trip(self):
        stock = Stock.from_dict({"stock_id": "sto_1", "unknown": 1})
        self.assertEqual(Stock.from_dict(stock.to_dict()), stock)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Stock("sto_1").is_final())


class TransferTest(unittest.TestCase):
    def test_round_trip(self):
        transfer = Transfer.from_dict({"transfer_id": "tra_1", "unknown": 1})
        self.assertEqual(Transfer.from_dict(transfer.to_dict()), transfer)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Transfer("tra_1").is_final())


if __name__ == "__main__":
    unittest.main()
