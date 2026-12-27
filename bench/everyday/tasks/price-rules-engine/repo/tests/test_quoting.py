"""The 2026 policy (docs/pricing-2026/policy.md)."""
import unittest

from counter.errors import OrderError
from counter.quoting import quote


def order(*lines, customer="C1005", delivery=None):
    return {"customer": customer, "date": "2026-11-20", "delivery": delivery or {"method": "collect"},
            "lines": [{"sku": sku, "quantity": quantity} for sku, quantity in lines]}


class Quoting(unittest.TestCase):
    def test_fixings_are_priced_by_the_hundred(self):
        found = quote(order(("FX-303", 350)))
        self.assertEqual(found["lines"], [{"sku": "FX-303", "quantity": 350, "gross": 763, "discount": 0, "net": 763}])
        self.assertEqual((found["goods"], found["delivery"]), (763, 0))

    def test_a_tier_takes_its_percentage_off_every_line(self):
        found = quote(order(("HT-630", 3), customer="C1006"))
        self.assertEqual([(l["gross"], l["discount"], l["net"]) for l in found["lines"]], [(4275, 321, 3954)])

    def test_no_vat_on_a_safety_helmet(self):
        found = quote(order(("WW-801", 2)))
        self.assertEqual((found["vat"], found["total"]), (0, 1940))

    def test_delivery(self):
        near, far = ({"method": "deliver", "postcode": p} for p in ("KD4 7QX", "GA2 1PL"))
        found = quote(order(("HT-630", 1), delivery=near))
        self.assertEqual((found["delivery"], found["vat"]), (595, 404))
        self.assertEqual(quote(order(("SH-503", 6), customer="C1003", delivery=near))["goods"], 21416)
        self.assertEqual(quote(order(("SH-503", 6), customer="C1003", delivery=near))["delivery"], 0)
        self.assertEqual(quote(order(("SH-503", 6), customer="C1003", delivery=far))["delivery"], 1650)

    def test_an_order_that_cannot_be_priced(self):
        for bad in (order(), order(("AB-101", 0)), order(("AB-101", 1.5)), order(("XX-999", 1)),
                    order(("AB-101", 1), customer="C9999"),
                    order(("AB-101", 1), delivery={"method": "deliver", "postcode": "QQ1 1QQ"})):
            with self.assertRaises(OrderError):
                quote(bad)


if __name__ == "__main__":
    unittest.main()
