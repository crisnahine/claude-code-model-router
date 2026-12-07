"""Tests for billing.invoices."""
import unittest

from billing import invoices

RECORDS = [{'invoice_id': 'INV-2726',
            'customer': 'hooli',
            'lines': 9,
            'cents': 37850,
            'state': 'paid',
            'currency': 'GBP'},
           {'invoice_id': 'INV-5833',
            'customer': 'initech',
            'lines': 9,
            'cents': 58550,
            'state': 'open',
            'currency': 'EUR'},
           {'invoice_id': 'INV-8923',
            'customer': 'initech',
            'lines': 4,
            'cents': 31625,
            'state': 'void',
            'currency': 'EUR'},
           {'invoice_id': 'INV-9505',
            'customer': 'acme',
            'lines': 2,
            'cents': 27050,
            'state': 'overdue',
            'currency': 'USD'},
           {'invoice_id': 'INV-5811',
            'customer': 'initech',
            'lines': 3,
            'cents': 58200,
            'state': 'paid',
            'currency': 'GBP'},
           {'invoice_id': 'INV-9624',
            'customer': 'globex',
            'lines': 4,
            'cents': 10400,
            'state': 'overdue',
            'currency': 'GBP'},
           {'invoice_id': 'INV-5288',
            'customer': 'umbrella',
            'lines': 1,
            'cents': 24925,
            'state': 'paid',
            'currency': 'EUR'},
           {'invoice_id': 'INV-7888',
            'customer': 'hooli',
            'lines': 7,
            'cents': 37550,
            'state': 'paid',
            'currency': 'GBP'},
           {'invoice_id': 'INV-1450',
            'customer': 'umbrella',
            'lines': 8,
            'cents': 48699,
            'state': 'open',
            'currency': 'GBP'},
           {'invoice_id': 'INV-0584',
            'customer': 'hooli',
            'lines': 1,
            'cents': 47900,
            'state': 'open',
            'currency': 'EUR'}]


class InvoicesTest(unittest.TestCase):
    def test_invoice_ids_by_customer_1(self):
        self.assertEqual(
            invoices.invoice_ids_by_customer(RECORDS[3:10]),
            {'acme': ['INV-9505'],
             'globex': ['INV-9624'],
             'hooli': ['INV-7888', 'INV-0584'],
             'initech': ['INV-5811'],
             'umbrella': ['INV-5288', 'INV-1450']},
        )

    def test_total_by_currency_1(self):
        self.assertEqual(
            invoices.total_by_currency(RECORDS[1:10]),
            {'EUR': 163000, 'GBP': 154849, 'USD': 27050},
        )

    def test_total_by_currency_2(self):
        self.assertEqual(
            invoices.total_by_currency(RECORDS[3:9]),
            {'EUR': 24925, 'GBP': 154849, 'USD': 27050},
        )

    def test_customer_summary_1(self):
        self.assertEqual(
            invoices.customer_summary(RECORDS[2:8], 'initech'),
            {'average': 44912.5, 'count': 2},
        )

    def test_customer_summary_2(self):
        self.assertEqual(
            invoices.customer_summary(RECORDS[3:7], 'nobody'),
            {'average': 0, 'count': 0},
        )

    def test_scale_cents_1(self):
        self.assertEqual(
            invoices.scale_cents(RECORDS[2:8], 90),
            [28463, 24345, 52380, 9360, 22433, 33795],
        )

    def test_scale_cents_2(self):
        self.assertEqual(
            invoices.scale_cents(RECORDS[3:9], 110),
            [29755, 64020, 11440, 27418, 41305, 53569],
        )

    def test_move_void_to_overdue_1(self):
        self.assertEqual(
            invoices.move_void_to_overdue(RECORDS[2:10], True),
            [],
        )

    def test_move_void_to_overdue_2(self):
        self.assertEqual(
            invoices.move_void_to_overdue(RECORDS[3:10], False),
            [],
        )

    def test_currency_shares_1(self):
        self.assertEqual(
            invoices.currency_shares(RECORDS[0:4]),
            {'EUR': 58, 'GBP': 24, 'USD': 17},
        )

    def test_page_of_invoices_1(self):
        self.assertEqual(
            invoices.page_of_invoices(RECORDS[1:5], 1, 2),
            {'items': ['INV-5833', 'INV-8923'], 'more': True},
        )


if __name__ == "__main__":
    unittest.main()
