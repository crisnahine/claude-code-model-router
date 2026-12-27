import unittest

from tests.helpers import CATALOG, account, brief, entry
from tollbook import invoicing

START = entry("2026-04-04T09:12:00Z", "start", plan="starter", seats=1)
CHANGE = entry("2026-04-24T14:37:20Z", "change", plan="team", seats=2)


def build(number, *journal, **more):
    return invoicing.build(account(START, *journal, **more), number, CATALOG)


class WholePeriods(unittest.TestCase):
    def test_first(self):
        self.assertEqual(build(1), {
            "account": "test-account", "number": 1, "period": {"from": "2026-04-04", "to": "2026-05-03"},
            "currency": "EUR", "subtotal": 1390, "total": 1654,
            "lines": [{"kind": "plan", "item": "starter", "quantity": 1, "from": "2026-04-04", "to": "2026-05-03",
                       "days": 30, "amount": 1390, "tax_class": "standard"}],
            "taxes": [{"class": "standard", "base": 1390, "rate": 19000, "amount": 264}]})

    def test_add_ons_in_order_and_each_tax_class(self):
        found = build(2, entry("2026-04-10T08:00:00Z", "addon", addon="sandbox"),
                      entry("2026-04-11T08:00:00Z", "addon", addon="handbooks"))
        self.assertEqual(brief(found), [("plan", "starter", 1, 31, 1390), ("addon", "handbooks", 1, 31, 1745),
                                        ("addon", "sandbox", 1, 31, 2700)])
        self.assertEqual([(t["class"], t["base"], t["amount"]) for t in found["taxes"]],
                         [("reduced", 1745, 122), ("standard", 4090, 777)])

    def test_coupon_counts_for_whole_periods(self):
        coupon = entry("2026-05-04T21:00:00Z", "coupon", percent=20)
        self.assertEqual([build(n, coupon)["subtotal"] for n in (1, 2, 3)], [1390, 1112, 1112])


class AfterAChange(unittest.TestCase):
    def test_credit_and_charge(self):
        found = build(2, CHANGE)
        self.assertEqual(brief(found), [("credit", "starter", 1, 10, -463), ("charge", "team", 3, 10, 2790),
                                        ("plan", "team", 3, 31, 8370)])
        self.assertEqual((found["subtotal"], found["taxes"][0]["amount"], found["total"]), (10697, 2032, 12729))
        self.assertEqual((found["lines"][0]["from"], found["lines"][0]["to"]), ("2026-04-24", "2026-05-03"))

    def test_next_invoice_is_plain_again(self):
        self.assertEqual(brief(build(3, CHANGE)), [("plan", "team", 3, 30, 8370)])

    def test_first_day_needs_no_adjustment(self):
        change = entry("2026-05-04T10:00:00Z", "change", plan="team", seats=5)
        self.assertEqual(brief(build(2, change)), [("plan", "team", 5, 31, 13950)])
        self.assertEqual(brief(build(3, change)), [("plan", "team", 5, 30, 13950)])


class AfterACancellation(unittest.TestCase):
    def test_credit_from_the_day_after(self):
        found = build(2, entry("2026-04-23T10:00:00Z", "cancel"))
        self.assertEqual(brief(found), [("credit", "starter", 1, 10, -463)])
        self.assertEqual(found["total"], -551)
        self.assertIsNone(build(3, entry("2026-04-23T10:00:00Z", "cancel")))

    def test_on_the_last_day(self):
        self.assertIsNone(build(2, entry("2026-05-03T10:00:00Z", "cancel")))

    def test_build_all_leaves_empty_periods_out(self):
        raw = account(START, entry("2026-06-23T10:00:00Z", "cancel"))
        self.assertEqual([i["number"] for i in invoicing.build_all(raw, 12, CATALOG)], [1, 2, 3, 4])


if __name__ == "__main__":
    unittest.main()
