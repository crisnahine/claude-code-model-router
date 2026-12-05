"""Tests for the records."""
import unittest

from geo.models import Place, Zone


class PlaceTest(unittest.TestCase):
    def test_round_trip(self):
        place = Place.from_dict({"place_id": "pla_1", "unknown": 1})
        self.assertEqual(Place.from_dict(place.to_dict()), place)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Place("pla_1").is_final())


class ZoneTest(unittest.TestCase):
    def test_round_trip(self):
        zone = Zone.from_dict({"zone_id": "zon_1", "unknown": 1})
        self.assertEqual(Zone.from_dict(zone.to_dict()), zone)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Zone("zon_1").is_final())


if __name__ == "__main__":
    unittest.main()
