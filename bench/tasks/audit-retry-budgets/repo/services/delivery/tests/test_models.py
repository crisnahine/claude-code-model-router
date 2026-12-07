"""Tests for the records."""
import unittest

from delivery.models import Slot, Route


class SlotTest(unittest.TestCase):
    def test_round_trip(self):
        slot = Slot.from_dict({"slot_id": "slo_1", "unknown": 1})
        self.assertEqual(Slot.from_dict(slot.to_dict()), slot)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Slot("slo_1").is_final())


class RouteTest(unittest.TestCase):
    def test_round_trip(self):
        route = Route.from_dict({"route_id": "rou_1", "unknown": 1})
        self.assertEqual(Route.from_dict(route.to_dict()), route)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Route("rou_1").is_final())


if __name__ == "__main__":
    unittest.main()
