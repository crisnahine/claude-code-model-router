#@new 2
import unittest

from stockroom import purchasing, receiving, retry, stock_cache
from stockroom.errors import Refused
from stockroom.store import Store
from stockroom.suppliers import Supplier

NOW = 1_700_000_000_000


class PurchasingTests(unittest.TestCase):
    def setUp(self):
        retry.SLEEP = lambda seconds: None
        stock_cache.clear()
        self.store = Store()
        self.store.add_sku("bolt", 10, 25)
        self.clerk = self.store.add_user("cy", "clerk")
        self.boss = self.store.add_user("bo", "approver")
        self.supplier = Supplier()

    def sent(self, qty=5):
        po = purchasing.create(self.store, self.clerk, [("bolt", qty, 12)], NOW)
        purchasing.approve(self.store, self.boss, po["id"], self.supplier, NOW)
        return po["id"]

    def test_a_clerk_cannot_approve(self):
        po = purchasing.create(self.store, self.clerk, [("bolt", 5, 12)], NOW)
        with self.assertRaises(Refused):
            purchasing.approve(self.store, self.clerk, po["id"], self.supplier, NOW)

    def test_approval_sends_the_order_once(self):
        po_id = self.sent()
        self.assertEqual(self.store.pos[po_id]["state"], "sent")
        self.assertEqual(len(self.supplier.orders), 1)

    def test_a_supplier_that_is_down_leaves_the_order_approved(self):
        self.supplier.down = 5
        po = purchasing.create(self.store, self.clerk, [("bolt", 5, 12)], NOW)
        self.assertEqual(purchasing.approve(self.store, self.boss, po["id"], self.supplier, NOW), ("approved", None))

    def test_receiving_adds_stock_and_closes_the_order(self):
        po_id = self.sent(5)
        self.assertEqual(receiving.receive(self.store, po_id, "bolt", 2, NOW), "partial")
        self.assertEqual(receiving.receive(self.store, po_id, "bolt", 3, NOW), "received")
        self.assertEqual(self.store.skus["bolt"]["on_hand"], 15)

    def test_receiving_a_sku_that_is_not_on_the_order_is_refused(self):
        po_id = self.sent()
        self.store.add_sku("nut", 1, 5)
        with self.assertRaises(Refused):
            receiving.receive(self.store, po_id, "nut", 1, NOW)


if __name__ == "__main__":
    unittest.main()
