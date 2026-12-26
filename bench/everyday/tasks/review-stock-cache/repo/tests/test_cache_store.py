import unittest

from stockroom.cache import LevelStore
from stockroom.cache.keys import level_key, network_key
from stockroom.models import StockLevel
from tests.support import FakeClock


def level(available, sku="STOVE-1"):
    return StockLevel(sku, "HAL", "web", available, 0, available)


class LevelStoreTest(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.store = LevelStore(ttl_seconds=30, stale_seconds=300, max_entries=3, ticks=self.clock.ticks)

    def put(self, key, available):
        self.store.put(key, level(available), self.store.mark())

    def test_get(self):
        self.assertIsNone(self.store.get("a"))
        self.put("a", 0)
        self.assertEqual(self.store.get("a"), level(0))
        self.assertEqual(self.store.get_many(["a", "b"]), {"a": level(0)})

    def test_a_level_gets_too_old(self):
        self.put("a", 4)
        self.clock.time += 30
        self.assertIsNone(self.store.get("a"))
        self.assertEqual(self.store.get_stale("a"), level(4))
        self.clock.time += 270
        self.assertIsNone(self.store.get_stale("a"))

    def test_the_least_used_goes_first(self):
        for key in "abc":
            self.put(key, 1)
        self.store.get("a")
        self.put("d", 1)
        self.assertEqual(sorted(self.store.get_many("abcd")), ["a", "c", "d"])

    def test_drop(self):
        self.put("a", 1)
        mark = self.store.mark()
        self.store.drop(["a", "never there"])
        self.assertIsNone(self.store.get_stale("a"))
        self.store.put("a", level(1), mark)
        self.assertIsNone(self.store.get("a"))
        self.put("a", 2)
        self.assertEqual(self.store.get("a"), level(2))

    def test_counters(self):
        self.put("a", 1)
        self.store.get("a")
        self.store.get("b")
        self.clock.time += 12
        self.assertEqual(self.store.counters(), {"entries": 1, "hits": 1, "misses": 1, "drops": 0, "idle_seconds": 12})


class KeysTest(unittest.TestCase):
    def test_keys_differ(self):
        keys = {level_key(sku, warehouse, channel) for sku in ("STOVE-1", "STOVE-2") for warehouse in ("HAL", "NOR")
                for channel in ("web", "shop")}
        keys |= {network_key("STOVE-1", "web"), network_key("STOVE-1", "shop")}
        self.assertEqual(len(keys), 10)


if __name__ == "__main__":
    unittest.main()
