import unittest

from counter import catalog, customers
from counter.errors import OrderError


class Catalog(unittest.TestCase):
    def test_a_product_has_what_the_invoice_prints(self):
        found = catalog.product("AB-140")
        self.assertEqual((found.sku, found.description, found.unit), ("AB-140", "Abrasive roll 115 mm x 50 m, P80", "roll"))

    def test_fixings_are_priced_by_the_hundred(self):
        self.assertEqual(catalog.product("FX-301").per, 100)
        self.assertEqual(catalog.product("HT-601").per, 1)

    def test_search_wants_every_word(self):
        found = [p.sku for p in catalog.search("birch 18")]
        self.assertEqual(found, ["SH-505"])

    def test_what_we_do_not_have(self):
        with self.assertRaises(OrderError):
            catalog.product("ZZ-100")
        with self.assertRaises(OrderError):
            customers.customer("C0001")

    def test_tiers(self):
        self.assertEqual([customers.customer(c).tier for c in ("C1003", "C1006", "C1005")], ["Gold", "Silver", None])


if __name__ == "__main__":
    unittest.main()
