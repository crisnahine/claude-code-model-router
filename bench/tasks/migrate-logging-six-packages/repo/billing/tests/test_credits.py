"""Tests for billing.credits."""
import unittest

from billing import credits

RECORDS = [{'invoice_id': 'INV-8823',
            'customer': 'initech',
            'lines': 3,
            'cents': 17100,
            'state': 'overdue',
            'currency': 'EUR'},
           {'invoice_id': 'INV-9931',
            'customer': 'globex',
            'lines': 1,
            'cents': 50100,
            'state': 'void',
            'currency': 'USD'},
           {'invoice_id': 'INV-1410',
            'customer': 'umbrella',
            'lines': 8,
            'cents': 59925,
            'state': 'paid',
            'currency': 'EUR'},
           {'invoice_id': 'INV-1213',
            'customer': 'umbrella',
            'lines': 7,
            'cents': 32600,
            'state': 'open',
            'currency': 'EUR'},
           {'invoice_id': 'INV-2432',
            'customer': 'acme',
            'lines': 8,
            'cents': 52325,
            'state': 'overdue',
            'currency': 'USD'},
           {'invoice_id': 'INV-8898',
            'customer': 'umbrella',
            'lines': 5,
            'cents': 43450,
            'state': 'paid',
            'currency': 'EUR'},
           {'invoice_id': 'INV-8676',
            'customer': 'hooli',
            'lines': 2,
            'cents': 11225,
            'state': 'open',
            'currency': 'GBP'},
           {'invoice_id': 'INV-4203',
            'customer': 'hooli',
            'lines': 3,
            'cents': 38399,
            'state': 'paid',
            'currency': 'USD'},
           {'invoice_id': 'INV-9208',
            'customer': 'acme',
            'lines': 7,
            'cents': 56600,
            'state': 'void',
            'currency': 'USD'},
           {'invoice_id': 'INV-1638',
            'customer': 'initech',
            'lines': 7,
            'cents': 25900,
            'state': 'void',
            'currency': 'EUR'}]


class CreditsTest(unittest.TestCase):
    def test_set_cents_1(self):
        self.assertEqual(
            credits.set_cents(RECORDS[0], 'ops', 17600),
            {'cents': 17600,
             'currency': 'EUR',
             'customer': 'initech',
             'invoice_id': 'INV-8823',
             'lines': 3,
             'state': 'overdue'},
        )

    def test_set_cents_2(self):
        self.assertEqual(
            credits.set_cents(RECORDS[3], 'lee', 32600),
            {'cents': 32600,
             'currency': 'EUR',
             'customer': 'umbrella',
             'invoice_id': 'INV-1213',
             'lines': 7,
             'state': 'open'},
        )

    def test_currency_shares_1(self):
        self.assertEqual(
            credits.currency_shares(RECORDS[0:5]),
            {'EUR': 51, 'USD': 48},
        )

    def test_invoice_problems_1(self):
        self.assertEqual(
            credits.invoice_problems({'invoice_id': 'INV-8898', 'customer': 'umbrella', 'lines': -1, 'cents': 43450, 'state': 'unknown', 'currency': 'EUR'}),
            ['negative lines', 'unknown state'],
        )

    def test_by_cents_1(self):
        self.assertEqual(
            credits.by_cents(RECORDS[1:6]),
            [{'cents': 59925,
              'currency': 'EUR',
              'customer': 'umbrella',
              'invoice_id': 'INV-1410',
              'lines': 8,
              'state': 'paid'},
             {'cents': 52325,
              'currency': 'USD',
              'customer': 'acme',
              'invoice_id': 'INV-2432',
              'lines': 8,
              'state': 'overdue'},
             {'cents': 50100,
              'currency': 'USD',
              'customer': 'globex',
              'invoice_id': 'INV-9931',
              'lines': 1,
              'state': 'void'},
             {'cents': 43450,
              'currency': 'EUR',
              'customer': 'umbrella',
              'invoice_id': 'INV-8898',
              'lines': 5,
              'state': 'paid'},
             {'cents': 32600,
              'currency': 'EUR',
              'customer': 'umbrella',
              'invoice_id': 'INV-1213',
              'lines': 7,
              'state': 'open'}],
        )

    def test_find_invoice_1(self):
        self.assertEqual(
            credits.find_invoice(RECORDS[1:5], 'INV-2432'),
            {'cents': 52325,
             'currency': 'USD',
             'customer': 'acme',
             'invoice_id': 'INV-2432',
             'lines': 8,
             'state': 'overdue'},
        )

    def test_find_invoice_2(self):
        self.assertEqual(
            credits.find_invoice(RECORDS[2:10], 'INV-0000'),
            None,
        )

    def test_over_lines_1(self):
        self.assertEqual(
            credits.over_lines(RECORDS[3:8], 5),
            ['INV-1213', 'INV-2432'],
        )

    def test_over_lines_2(self):
        self.assertEqual(
            credits.over_lines(RECORDS[2:9], 9),
            [],
        )


if __name__ == "__main__":
    unittest.main()
