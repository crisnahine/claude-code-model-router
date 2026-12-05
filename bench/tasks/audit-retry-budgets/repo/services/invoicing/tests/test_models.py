"""Tests for the records."""
import unittest

from invoicing.models import Invoice, Reminder


class InvoiceTest(unittest.TestCase):
    def test_round_trip(self):
        invoice = Invoice.from_dict({"invoice_id": "inv_1", "unknown": 1})
        self.assertEqual(Invoice.from_dict(invoice.to_dict()), invoice)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Invoice("inv_1").is_final())


class ReminderTest(unittest.TestCase):
    def test_round_trip(self):
        reminder = Reminder.from_dict({"reminder_id": "rem_1", "unknown": 1})
        self.assertEqual(Reminder.from_dict(reminder.to_dict()), reminder)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Reminder("rem_1").is_final())


if __name__ == "__main__":
    unittest.main()
