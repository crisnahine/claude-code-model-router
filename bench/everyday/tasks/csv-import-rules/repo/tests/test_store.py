import json
import tempfile
import unittest
from pathlib import Path

from tests.helpers import TODAY, customer
from tradebook.record import is_closed
from tradebook.store import Store


class StoreTest(unittest.TestCase):
    def test_copies_go_in_and_out(self):
        first = customer("ZW01045")
        register = Store([first])
        first["name"] = "Somebody else"
        register.get("ZW01045")["name"] = "Nobody"
        self.assertEqual(register.get("ZW01045")["name"], "Bouwbedrijf Terpstra")
        self.assertIsNone(register.get("ZW01058"))
        self.assertIn("ZW01045", register)

    def test_a_record_must_be_whole(self):
        whole = customer("ZW01045")
        for broken in ({key: whole[key] for key in list(whole)[:-1]}, dict(whole, credit_limit="0"), dict(whole, email=None),
                       dict(whole, payment_days=True), dict(reversed(list(whole.items())))):
            with self.assertRaises(ValueError):
                Store([broken])

    def test_save_and_load(self):
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / "register.json")
            self.assertEqual(len(Store.load(path)), 0)
            register = Store([customer("ZW01058", city="Štúrovo"), customer("ZW01045")], path)
            register.save()
            again = Store.load(path)
            self.assertEqual(again.all(), register.all())
            self.assertEqual([record["ref"] for record in json.loads(Path(path).read_text("utf-8"))["customers"]], ["ZW01045", "ZW01058"])
            self.assertEqual([entry.name for entry in Path(folder).iterdir()], ["register.json"])

    def test_closed(self):
        self.assertFalse(is_closed(customer("ZW01045"), TODAY))
        self.assertTrue(is_closed(customer("ZW01045", closed_on="2026-03-07"), TODAY))
        self.assertFalse(is_closed(customer("ZW01045", closed_on="2026-03-08"), TODAY))
