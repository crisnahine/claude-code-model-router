import sys
import unittest
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent)]

import fake_quillcache  # noqa: E402

fake_quillcache.install()

from pellworth.basket import coupons, store  # noqa: E402
from pellworth.infra.caches import BASKETS, COUNTERS  # noqa: E402


class Baskets(unittest.TestCase):
    def setUp(self):
        BASKETS.items.clear()
        COUNTERS.items.clear()

    def test_adding_twice(self):
        store.add("b1", "APPLE-6")
        self.assertEqual(store.add("b1", "APPLE-6", 2), {"APPLE-6": 3})

    def test_no_more_than_99_of_one(self):
        self.assertEqual(store.add("b1", "APPLE-6", 200), {"APPLE-6": 99})

    def test_signing_in_keeps_the_larger_quantity(self):
        store.save("customer:7", {"MILK-2L": 1, "BREAD": 2}, customer_id=7)
        store.add("b1", "MILK-2L", 3)
        self.assertEqual(store.merge("b1", 7), {"MILK-2L": 3, "BREAD": 2})
        self.assertEqual(store.load("b1"), {})

    def test_the_last_coupon(self):
        self.assertEqual(coupons.open_campaign("SPRING", 4, days=10), 1)
        self.assertEqual([coupons.take("SPRING"), coupons.take("SPRING")], [True, False])
        coupons.give_back("SPRING")
        self.assertTrue(coupons.take("SPRING"))


if __name__ == "__main__":
    unittest.main()
