"""Tests for the records."""
import unittest

from shipping.models import Shipment, Label


class ShipmentTest(unittest.TestCase):
    def test_round_trip(self):
        shipment = Shipment.from_dict({"shipment_id": "shi_1", "unknown": 1})
        self.assertEqual(Shipment.from_dict(shipment.to_dict()), shipment)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Shipment("shi_1").is_final())


class LabelTest(unittest.TestCase):
    def test_round_trip(self):
        label = Label.from_dict({"label_id": "lab_1", "unknown": 1})
        self.assertEqual(Label.from_dict(label.to_dict()), label)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Label("lab_1").is_final())


if __name__ == "__main__":
    unittest.main()
