"""The 2027 policy (docs/pricing/policy-2027.md)."""
import unittest

from counter.errors import OrderError
from counter.quoting import quote


def order(*lines, customer="C1005", date="2027-08-10", promotion=None, postcode=None):
    delivery = {"method": "deliver", "postcode": postcode} if postcode else {"method": "collect"}
    return {"customer": customer, "date": date, "promotion": promotion, "delivery": delivery,
            "lines": [{"sku": sku, "quantity": quantity} for sku, quantity in lines]}


class Quoting(unittest.TestCase):
    def test_the_example_of_the_policy(self):
        found = quote(order(("FX-303", 350), ("HT-612", 6), ("WW-801", 2), ("HT-612", 2),
                            customer="C1010", date="2027-05-09", postcode="TB14 3RD"))
        self.assertEqual(found["lines"], [
            {"sku": "FX-303", "quantity": 350, "gross": 795, "discount": 80, "rebate": 0, "net": 715},
            {"sku": "HT-612", "quantity": 6, "gross": 6786, "discount": 339, "rebate": 0, "net": 6447},
            {"sku": "WW-801", "quantity": 2, "gross": 1970, "discount": 0, "rebate": 0, "net": 1970},
            {"sku": "HT-612", "quantity": 2, "gross": 2262, "discount": 113, "rebate": 0, "net": 2149},
        ])
        self.assertEqual((found["goods"], found["delivery"], found["vat"], found["total"]),
                         (11281, 650, 1992, 13923))
        self.assertIsNone(found["promotion"])

    def test_an_amount_that_does_not_divide_is_spread_to_the_penny(self):
        found = quote(order(("AB-101", 60), ("AB-102", 60), ("AB-103", 60), promotion="grit15", date="2027-03-21"))
        self.assertEqual(found["promotion"], "GRIT15")
        self.assertEqual(sum(line["discount"] for line in found["lines"]), 4000)

    def test_no_small_order_charge_for_gold(self):
        charges = [quote(order(("HT-653", 2), customer=c, postcode="KD4 1AA"))["small_order_charge"]
                   for c in ("C1007", "C1002")]
        self.assertEqual(charges, [0, 495])

    def test_an_order_that_cannot_be_priced(self):
        for bad in (order(), order(("AB-101", 0)), order(("AB-101", 1.5)), order(("AD-240", 1)),
                    order(("AB-101", 1), customer="C9999"), order(("AB-101", 1), postcode="QQ1 1QQ")):
            with self.assertRaises(OrderError):
                quote(bad)


if __name__ == "__main__":
    unittest.main()
