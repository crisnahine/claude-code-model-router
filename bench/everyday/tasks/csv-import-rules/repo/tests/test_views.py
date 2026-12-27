import tempfile
import unittest
from pathlib import Path

from tests.helpers import TODAY, customer, store
from tradebook import export, labels, search, stats

DUBLIN = dict(name="Brannigan Kitchens", street="4 Quay Road", postcode="D02 A1B2", city="Dublin", country="IE", vat_id="IE1234567A")


class ViewsTest(unittest.TestCase):
    def setUp(self):
        self.store = store(
            customer("ZW01045", credit_limit=500000, payment_days=60),
            customer("ZW01058", name="Atelier Żaneta", city="Kampen", postcode="8261 CD", parent_ref="ZW01045"),
            customer("DB00014", email="info@brannigan.example", invoice_by="email", **DUBLIN),
            customer("EN00132", closed_on="2024-12-31", postcode="7511 AA", city="Enschede"))

    def test_find(self):
        self.assertEqual([hit["ref"] for hit in search.find(self.store, "zaneta")], ["ZW01058"])
        self.assertEqual([hit["ref"] for hit in search.find(self.store, "TERP zwolle")], ["ZW01045"])
        self.assertEqual([hit["ref"] for hit in search.find(self.store, "bouw")], ["EN00132", "ZW01045"])
        self.assertEqual(search.find(self.store, "  "), [])

    def test_export(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "customers.txt"
            self.assertEqual(export.write(self.store, str(path), TODAY), 4)
            lines = path.read_bytes().decode("cp1252").split("\r\n")
        self.assertEqual(lines[1], "DB00014|BRANNIGAN KITCHENS|4 Quay Road|D02 A1B2|DUBLIN|IE|IE1234567A|EUR|0.00|N30|E|"
                                   "info@brannigan.example|DB00014|N")
        self.assertIn("|5000.00|N60|P||ZW01045|N", lines[3])
        self.assertTrue(lines[2].endswith("|Y"))
        self.assertIn("ATELIER ?ANETA", lines[4])
        self.assertIn("|ZW01045|N", lines[4])

    def test_labels(self):
        self.assertEqual(labels.for_country(self.store, "NL", TODAY), [["Bouwbedrijf Terpstra", "Molenlaan 12", "8011 AB  ZWOLLE"]])
        self.assertEqual(labels.for_country(self.store, "IE", TODAY),
                         [["Brannigan Kitchens", "4 Quay Road", "DUBLIN", "D02 A1B2", "IRELAND"]])
        with self.assertRaises(ValueError):
            labels.for_country(self.store, "XX", TODAY)

    def test_stats(self):
        lines = stats.lines(self.store, TODAY)
        self.assertEqual((lines[0], lines[-1]), ("4 customers, 3 of them open", "Credit granted: € 5,000.00"))
        self.assertIn("Zwolle           2", lines)
        self.assertFalse(any("Enschede" in line for line in lines))
