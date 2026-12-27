import unittest

from stockroom.errors import InvalidChange, NotEnoughStock, UnknownChannel, UnknownSku, UnknownWarehouse
from stockroom.events import KitDefined, SafetyChanged, StockChanged
from stockroom.models import OrderLine
from tests.support import StockTest, lines


class ServiceTest(StockTest):
    cache_enabled = False

    def setUp(self):
        super().setUp()
        self.seen = []
        for event_type in (StockChanged, SafetyChanged, KitDefined):
            self.app.bus.subscribe(event_type, self.seen.append)

    def test_level_of_an_item(self):
        self.service.set_safety("STOVE-1", "marketplace", 4)
        level = self.service.get_level("STOVE-1", "HAL", "marketplace")
        self.assertEqual((level.on_hand, level.reserved, level.available), (12, 0, 8))
        self.assertEqual(self.service.get_level("STOVE-1", "HAL", "web").available, 12)
        self.assertEqual(self.service.get_level("STOVE-1", "SHP", "web").available, 0)

    def test_level_is_never_below_zero(self):
        self.service.set_safety("TENT-DUO", "web", 50)
        self.assertEqual(self.available("TENT-DUO", "HAL"), 0)

    def test_level_of_a_kit(self):
        self.assertEqual(self.available("KIT-WEEKEND", "HAL"), 8)
        self.assertEqual(self.available("KIT-WEEKEND", "NOR"), 3)
        self.assertEqual(self.available("KIT-WEEKEND", "HAL-2"), 0)
        self.assertEqual(self.service.get_network_level("KIT-WEEKEND", "web").available, 11)

    def test_levels_come_in_the_order_asked(self):
        got = self.service.get_levels(["STOVE-1", "TENT-DUO", "STOVE-1"], "HAL", "web")
        self.assertEqual([level.sku for level in got], ["STOVE-1", "TENT-DUO", "STOVE-1"])
        self.assertIsNot(got[0], got[2])

    def test_unknown(self):
        with self.assertRaises(UnknownSku):
            self.service.get_levels(["STOVE-1", "STOVE-9"], "HAL", "web")
        with self.assertRaises(UnknownWarehouse):
            self.service.get_level("STOVE-1", "ALL", "web")
        with self.assertRaises(UnknownChannel):
            self.service.get_network_level("STOVE-1", "phone")

    def test_reserving_a_kit_reserves_its_parts(self):
        self.service.reserve_order("F00000001", "HAL", "web", lines(KIT_WEEKEND=2, STOVE_1=1))
        self.assertEqual(self.available("STOVE-1", "HAL"), 9)
        self.assertEqual(self.available("MAT-FOAM", "HAL"), 36)
        self.assertEqual({(event.sku, event.reason) for event in self.seen},
                         {("TENT-DUO", "reserved"), ("MAT-FOAM", "reserved"), ("STOVE-1", "reserved")})
        self.assertEqual(self.seen[0].kits, ("KIT-WEEKEND",))

    def test_reserves_all_or_nothing(self):
        with self.assertRaises(NotEnoughStock) as caught:
            self.service.reserve_order("F00000002", "NOR", "web", [OrderLine("STOVE-1", 1), OrderLine("TENT-DUO", 4)])
        self.assertEqual(caught.exception.short, {"TENT-DUO": 3})
        self.assertEqual(self.available("STOVE-1", "NOR"), 6)
        self.assertEqual(self.seen, [])

    def test_release_and_ship(self):
        self.service.reserve_order("F00000003", "HAL", "web", lines(TENT_DUO=2))
        self.service.release_order("F00000003")
        self.assertEqual(self.available("TENT-DUO", "HAL"), 8)
        self.service.reserve_order("F00000003", "HAL", "web", lines(TENT_DUO=2))
        self.service.ship_order("F00000003")
        level = self.service.get_level("TENT-DUO", "HAL", "web")
        self.assertEqual((level.on_hand, level.reserved, level.available), (6, 0, 6))
        with self.assertRaises(InvalidChange):
            self.service.ship_order("F00000003")

    def test_adjust_keeps_what_is_reserved(self):
        self.service.reserve_order("F00000004", "NOR", "web", lines(TENT_DUO=2))
        with self.assertRaises(InvalidChange):
            self.service.adjust("TENT-DUO", "NOR", -2, "broken")
        self.service.adjust("TENT-DUO", "NOR", -1, "broken")
        self.assertEqual(self.available("TENT-DUO", "NOR"), 0)

    def test_transfer(self):
        self.service.transfer("ROPE-60", "HAL-2", "NOR", 3)
        self.assertEqual((self.available("ROPE-60", "HAL-2"), self.available("ROPE-60", "NOR")), (4, 3))
        self.assertEqual(self.seen, [StockChanged("ROPE-60", ("HAL-2", "NOR"), "transferred", ())])
        with self.assertRaises(NotEnoughStock):
            self.service.transfer("ROPE-60", "HAL-2", "NOR", 5)
        self.assertEqual(len(self.seen), 1)

    def test_other_events(self):
        self.service.set_safety("MAT-FOAM", "web", 3)
        self.service.define_kit("KIT-WEEKEND", {"TENT-DUO": 1})
        self.assertEqual(self.seen, [SafetyChanged("MAT-FOAM", "web", ("KIT-WEEKEND",)), KitDefined("KIT-WEEKEND")])
        self.assertEqual(self.available("KIT-WEEKEND", "HAL"), 8)

    def test_a_kit_is_not_counted(self):
        for write in (lambda: self.service.receive("KIT-WEEKEND", "HAL", 1, "x"),
                      lambda: self.service.set_safety("KIT-WEEKEND", "web", 1),
                      lambda: self.service.define_kit("KIT-WEEKEND", {"KIT-WEEKEND": 1})):
            with self.assertRaises(InvalidChange):
                write()


if __name__ == "__main__":
    unittest.main()
