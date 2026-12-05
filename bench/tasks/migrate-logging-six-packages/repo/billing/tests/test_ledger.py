"""Tests for billing.ledger."""
import unittest

from billing import ledger

RECORDS = [{'invoice_id': 'INV-4015',
            'customer': 'acme',
            'lines': 8,
            'cents': 1900,
            'state': 'paid',
            'currency': 'EUR'},
           {'invoice_id': 'INV-1639',
            'customer': 'umbrella',
            'lines': 9,
            'cents': 54650,
            'state': 'void',
            'currency': 'USD'},
           {'invoice_id': 'INV-0214',
            'customer': 'acme',
            'lines': 0,
            'cents': 14725,
            'state': 'open',
            'currency': 'EUR'},
           {'invoice_id': 'INV-5418',
            'customer': 'initech',
            'lines': 0,
            'cents': 39800,
            'state': 'overdue',
            'currency': 'GBP'},
           {'invoice_id': 'INV-7519',
            'customer': 'umbrella',
            'lines': 8,
            'cents': 51350,
            'state': 'open',
            'currency': 'USD'},
           {'invoice_id': 'INV-4623',
            'customer': 'umbrella',
            'lines': 5,
            'cents': 49000,
            'state': 'overdue',
            'currency': 'EUR'},
           {'invoice_id': 'INV-5685',
            'customer': 'hooli',
            'lines': 3,
            'cents': 56450,
            'state': 'void',
            'currency': 'EUR'},
           {'invoice_id': 'INV-4067',
            'customer': 'initech',
            'lines': 2,
            'cents': 29050,
            'state': 'void',
            'currency': 'EUR'},
           {'invoice_id': 'INV-2449',
            'customer': 'initech',
            'lines': 5,
            'cents': 5300,
            'state': 'paid',
            'currency': 'EUR'},
           {'invoice_id': 'INV-1814',
            'customer': 'hooli',
            'lines': 0,
            'cents': 50425,
            'state': 'open',
            'currency': 'GBP'}]


class LedgerTest(unittest.TestCase):
    def test_scale_cents_1(self):
        self.assertEqual(
            ledger.scale_cents(RECORDS[2:10], 105),
            [15461, 41790, 53918, 51450, 59273, 30503, 5565, 52946],
        )

    def test_scale_cents_2(self):
        self.assertEqual(
            ledger.scale_cents(RECORDS[2:9], 90),
            [13253, 35820, 46215, 44100, 50805, 26145, 4770],
        )

    def test_count_by_state_1(self):
        self.assertEqual(
            ledger.count_by_state(RECORDS[1:7]),
            {'open': 2, 'overdue': 2, 'paid': 0, 'void': 2},
        )

    def test_count_by_state_2(self):
        self.assertEqual(
            ledger.count_by_state(RECORDS[0:8]),
            {'open': 2, 'overdue': 2, 'paid': 1, 'void': 3},
        )

    def test_currency_shares_1(self):
        self.assertEqual(
            ledger.currency_shares(RECORDS[1:8]),
            {'EUR': 50, 'GBP': 13, 'USD': 35},
        )

    def test_flag_overdue_1(self):
        self.assertEqual(
            ledger.flag_overdue(RECORDS[1:5], 'sam', 'customer request'),
            1,
        )

    def test_flag_overdue_2(self):
        self.assertEqual(
            ledger.flag_overdue(RECORDS[0:6], 'sam', 'customer request'),
            2,
        )

    def test_by_cents_1(self):
        self.assertEqual(
            ledger.by_cents(RECORDS[3:10]),
            [{'cents': 56450,
              'currency': 'EUR',
              'customer': 'hooli',
              'invoice_id': 'INV-5685',
              'lines': 3,
              'state': 'void'},
             {'cents': 51350,
              'currency': 'USD',
              'customer': 'umbrella',
              'invoice_id': 'INV-7519',
              'lines': 8,
              'state': 'open'},
             {'cents': 50425,
              'currency': 'GBP',
              'customer': 'hooli',
              'invoice_id': 'INV-1814',
              'lines': 0,
              'state': 'open'},
             {'cents': 49000,
              'currency': 'EUR',
              'customer': 'umbrella',
              'invoice_id': 'INV-4623',
              'lines': 5,
              'state': 'overdue'},
             {'cents': 39800,
              'currency': 'GBP',
              'customer': 'initech',
              'invoice_id': 'INV-5418',
              'lines': 0,
              'state': 'overdue'},
             {'cents': 29050,
              'currency': 'EUR',
              'customer': 'initech',
              'invoice_id': 'INV-4067',
              'lines': 2,
              'state': 'void'},
             {'cents': 5300,
              'currency': 'EUR',
              'customer': 'initech',
              'invoice_id': 'INV-2449',
              'lines': 5,
              'state': 'paid'}],
        )

    def test_rollup_by_customer_1(self):
        self.assertEqual(
            ledger.rollup_by_customer(RECORDS[3:8]),
            {'hooli': {'cents': 56450, 'lines': 3},
             'initech': {'cents': 68850, 'lines': 2},
             'umbrella': {'cents': 100350, 'lines': 13}},
        )


if __name__ == "__main__":
    unittest.main()
