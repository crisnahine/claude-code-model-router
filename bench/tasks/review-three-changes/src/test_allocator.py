#@new 1
import unittest

from stockroom import allocator, config, ledger, stock_cache, sweeper
from stockroom.errors import Refused
from stockroom.store import Store

NOW = 1_700_000_000_000


class AllocatorTests(unittest.TestCase):
    def setUp(self):
        stock_cache.clear()
        self.store = Store()
        self.store.add_sku("bolt", 10, 25)
        self.store.add_sku("nut", 4, 10)

    def test_a_reservation_holds_units_and_posts_a_hold(self):
        made = allocator.reserve(self.store, "O1", [("bolt", 3)], NOW)
        self.assertEqual(self.store.skus["bolt"]["reserved"], 3)
        self.assertEqual(len(ledger.entries(self.store, "hold")), 1)
        self.assertEqual(made[0]["state"], "held")

    def test_an_order_with_a_refused_line_holds_nothing(self):
        with self.assertRaises(Refused):
            allocator.reserve(self.store, "O1", [("bolt", 3), ("nope", 1)], NOW)
        self.assertEqual(self.store.skus["bolt"]["reserved"], 0)

    def test_a_backorder_needs_a_shipment_far_enough_off(self):
        self.store.shipments["nut"] = {"leaves_at": NOW + 10 * 24 * 3600 * 1000, "qty": 100}
        made = allocator.reserve(self.store, "O1", [("nut", 9)], NOW)
        self.assertTrue(made[0]["backorder"])
        with self.assertRaises(Refused):
            allocator.reserve(self.store, "O2", [("bolt", 50)], NOW)

    def test_the_sweeper_lets_go_of_old_holds(self):
        allocator.reserve(self.store, "O1", [("bolt", 3)], NOW)
        self.assertEqual(sweeper.sweep(self.store, NOW + config.RESERVE_TTL - 1), 0)
        self.assertEqual(sweeper.sweep(self.store, NOW + config.RESERVE_TTL), 1)
        self.assertEqual(self.store.skus["bolt"]["reserved"], 0)

    def test_void_batch_gives_the_units_back(self):
        allocator.reserve(self.store, "O1", [("bolt", 3), ("nut", 2)], NOW)
        ledger.void_batch(self.store, "O1")
        self.assertEqual((self.store.skus["bolt"]["reserved"], self.store.skus["nut"]["reserved"]), (0, 0))


if __name__ == "__main__":
    unittest.main()
