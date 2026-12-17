#@new 3
import unittest

from stockroom import config, credit_notes, invoicing, late_fees
from stockroom.errors import Refused
from stockroom.payments import Processor
from stockroom.store import Store

NOW = 1_700_000_000_000
CARD = "4242424242424242"


class InvoicingTests(unittest.TestCase):
    def setUp(self):
        self.store = Store()
        self.store.add_customer("acme", terms_days=30)
        self.processor = Processor()
        self.store.record_shipment("acme", "bolt", 10, 100)
        self.store.record_shipment("acme", "nut", 20, 50)

    def invoice(self):
        return invoicing.issue(self.store, "acme", NOW)

    def test_an_invoice_bills_every_unbilled_line_once(self):
        inv = self.invoice()
        self.assertEqual((inv["subtotal"], inv["tax"], inv["total"]), (2000, 165, 2165))
        self.assertIsNone(self.invoice())

    def test_an_invoice_falls_due_after_the_customers_terms(self):
        self.assertEqual(self.invoice()["due_at"], NOW + config.PAY_TERMS)

    def test_paying_charges_the_total(self):
        inv = self.invoice()
        invoicing.pay(self.store, self.processor, inv["id"], CARD, NOW)
        self.assertEqual(self.processor.charges["ch_1"]["amount"], 2165)
        with self.assertRaises(Refused):
            invoicing.pay(self.store, self.processor, inv["id"], CARD, NOW)

    def test_a_credit_note_pays_the_card_back(self):
        inv = self.invoice()
        invoicing.pay(self.store, self.processor, inv["id"], CARD, NOW)
        note = credit_notes.issue(self.store, self.processor, inv["id"], [("bolt", 2)], NOW)
        self.assertGreater(note["amount"], 0)
        self.assertEqual(len(self.processor.payouts), 1)

    def test_a_late_fee_is_added_to_an_overdue_invoice(self):
        inv = self.invoice()
        self.assertEqual(late_fees.apply(self.store, NOW + config.PAY_TERMS), [])
        self.assertEqual(late_fees.apply(self.store, NOW + config.PAY_TERMS + 1), [inv["id"]])
        self.assertEqual(inv["total"], 2165 + config.LATE_FEE)


if __name__ == "__main__":
    unittest.main()
