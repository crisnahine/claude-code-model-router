import unittest

from stockroom.errors import StorageUnavailable, UnknownSku
from tests.support import StockTest


class CountingService:
    """Passes the reading calls on and counts them. With `down`, the database doesn't answer."""

    def __init__(self, service):
        self.service = service
        self.calls = 0
        self.down = False

    def _pass(self, name, *args):
        self.calls += 1
        if self.down:
            raise StorageUnavailable("no answer")
        return getattr(self.service, name)(*args)

    def get_level(self, *args):
        return self._pass("get_level", *args)

    def get_levels(self, *args):
        return self._pass("get_levels", *args)

    def get_network_level(self, *args):
        return self._pass("get_network_level", *args)


class CachedReaderTest(StockTest):
    def setUp(self):
        super().setUp()
        self.levels._service = self.behind = CountingService(self.service)

    def test_second_read_is_answered_from_the_store(self):
        first = self.levels.get_level("STOVE-1", "HAL", "web")
        self.assertEqual(self.levels.get_level("STOVE-1", "HAL", "web"), first)
        self.levels.get_network_level("STOVE-1", "web")
        self.levels.get_network_level("STOVE-1", "web")
        self.assertEqual(self.behind.calls, 2)

    def test_a_caller_may_change_its_level(self):
        level = self.levels.get_level("STOVE-1", "HAL", "web")
        level.available = 0
        self.levels.get_level("STOVE-1", "HAL", "web").available = 1
        self.assertEqual(self.available("STOVE-1", "HAL"), 12)

    def test_list_of_levels(self):
        skus = ["TENT-DUO", "STOVE-1", "MAT-FOAM"]
        for _ in range(2):
            got = self.levels.get_levels(skus, "HAL", "web")
            self.assertEqual([(level.sku, level.available) for level in got],
                             [("TENT-DUO", 8), ("STOVE-1", 12), ("MAT-FOAM", 40)])
        self.assertEqual(self.behind.calls, 1)
        self.available("STOVE-1", "HAL")
        self.assertEqual(self.behind.calls, 1)

    def test_a_write_is_seen_at_once(self):
        for sku in ("STOVE-1", "KIT-WEEKEND"):
            self.available(sku, "HAL")
        self.levels.get_network_level("STOVE-1", "web")
        self.service.adjust("STOVE-1", "HAL", -7, "leak")
        self.assertEqual(self.available("STOVE-1", "HAL"), 5)
        self.assertEqual(self.available("KIT-WEEKEND", "HAL"), 5)
        self.assertEqual(self.levels.get_network_level("STOVE-1", "web").available, 11)

    def test_a_transfer_is_seen_at_both_ends(self):
        self.assertEqual((self.available("ROPE-60", "HAL-2"), self.available("ROPE-60", "NOR")), (7, 0))
        self.service.transfer("ROPE-60", "HAL-2", "NOR", 2)
        self.assertEqual((self.available("ROPE-60", "HAL-2"), self.available("ROPE-60", "NOR")), (5, 2))

    def test_safety_stock_counts_for_one_channel(self):
        self.assertEqual(self.available("KIT-WEEKEND", "NOR"), 3)
        self.assertEqual(self.available("KIT-WEEKEND", "NOR", "shop"), 3)
        self.service.set_safety("TENT-DUO", "web", 2)
        self.assertEqual(self.available("KIT-WEEKEND", "NOR"), 1)
        self.assertEqual(self.available("KIT-WEEKEND", "NOR", "shop"), 3)

    def test_fresh_goes_to_the_service(self):
        self.available("STOVE-1", "HAL")
        self.levels.get_level("STOVE-1", "HAL", "web", fresh=True)
        self.levels.get_levels(["STOVE-1"], "HAL", "web", fresh=True)
        self.assertEqual(self.behind.calls, 3)

    def test_unknown_sku_is_not_kept(self):
        for _ in range(2):
            with self.assertRaises(UnknownSku):
                self.levels.get_level("STOVE-9", "HAL", "web")
        self.assertEqual(self.behind.calls, 2)

    def test_database_down(self):
        self.available("STOVE-1", "HAL")
        self.clock.time += 100
        self.behind.down = True
        self.assertEqual(self.available("STOVE-1", "HAL"), 12)
        self.assertEqual(self.levels.get_levels(["STOVE-1"], "HAL", "web")[0].available, 12)
        with self.assertRaises(StorageUnavailable):
            self.levels.get_levels(["STOVE-1", "TENT-DUO"], "HAL", "web")
        with self.assertRaises(StorageUnavailable):
            self.levels.get_level("STOVE-1", "HAL", "web", fresh=True)
        self.clock.time += 200
        with self.assertRaises(StorageUnavailable):
            self.available("STOVE-1", "HAL")


if __name__ == "__main__":
    unittest.main()
