"""Tests for billing.statements."""
import unittest

from billing import statements

RECORDS = [{'invoice_id': 'INV-7047',
            'customer': 'hooli',
            'lines': 2,
            'cents': 43200,
            'state': 'open',
            'currency': 'EUR'},
           {'invoice_id': 'INV-7858',
            'customer': 'hooli',
            'lines': 0,
            'cents': 50399,
            'state': 'paid',
            'currency': 'GBP'},
           {'invoice_id': 'INV-0023',
            'customer': 'umbrella',
            'lines': 9,
            'cents': 3550,
            'state': 'overdue',
            'currency': 'EUR'},
           {'invoice_id': 'INV-6447',
            'customer': 'umbrella',
            'lines': 2,
            'cents': 47225,
            'state': 'void',
            'currency': 'EUR'},
           {'invoice_id': 'INV-1734',
            'customer': 'globex',
            'lines': 1,
            'cents': 54599,
            'state': 'paid',
            'currency': 'GBP'},
           {'invoice_id': 'INV-6733',
            'customer': 'acme',
            'lines': 4,
            'cents': 20950,
            'state': 'paid',
            'currency': 'USD'},
           {'invoice_id': 'INV-3905',
            'customer': 'initech',
            'lines': 4,
            'cents': 39825,
            'state': 'void',
            'currency': 'GBP'},
           {'invoice_id': 'INV-5460',
            'customer': 'hooli',
            'lines': 0,
            'cents': 35450,
            'state': 'void',
            'currency': 'USD'},
           {'invoice_id': 'INV-7043',
            'customer': 'initech',
            'lines': 8,
            'cents': 56150,
            'state': 'overdue',
            'currency': 'USD'},
           {'invoice_id': 'INV-3607',
            'customer': 'globex',
            'lines': 6,
            'cents': 57000,
            'state': 'overdue',
            'currency': 'USD'}]


class StatementsTest(unittest.TestCase):
    def test_set_cents_1(self):
        self.assertEqual(
            statements.set_cents(RECORDS[9], 'lee', 56700),
            {'cents': 56700,
             'currency': 'USD',
             'customer': 'globex',
             'invoice_id': 'INV-3607',
             'lines': 6,
             'state': 'overdue'},
        )

    def test_set_cents_2(self):
        self.assertEqual(
            statements.set_cents(RECORDS[8], 'batch', 56150),
            {'cents': 56150,
             'currency': 'USD',
             'customer': 'initech',
             'invoice_id': 'INV-7043',
             'lines': 8,
             'state': 'overdue'},
        )

    def test_parse_lines_1(self):
        self.assertEqual(
            statements.parse_lines(['', '12', '08', ' 7 ', '0']),
            [12, 8, 7, 0],
        )

    def test_parse_lines_2(self):
        self.assertEqual(
            statements.parse_lines(['2.5', '0', '12', 'ten', '-4']),
            [0, 12, -4],
        )

    def test_keep_allowed_currency_1(self):
        self.assertEqual(
            statements.keep_allowed_currency(RECORDS[1:9], ['EUR', 'GBP']),
            [{'cents': 50399,
              'currency': 'GBP',
              'customer': 'hooli',
              'invoice_id': 'INV-7858',
              'lines': 0,
              'state': 'paid'},
             {'cents': 3550,
              'currency': 'EUR',
              'customer': 'umbrella',
              'invoice_id': 'INV-0023',
              'lines': 9,
              'state': 'overdue'},
             {'cents': 47225,
              'currency': 'EUR',
              'customer': 'umbrella',
              'invoice_id': 'INV-6447',
              'lines': 2,
              'state': 'void'},
             {'cents': 54599,
              'currency': 'GBP',
              'customer': 'globex',
              'invoice_id': 'INV-1734',
              'lines': 1,
              'state': 'paid'},
             {'cents': 39825,
              'currency': 'GBP',
              'customer': 'initech',
              'invoice_id': 'INV-3905',
              'lines': 4,
              'state': 'void'}],
        )

    def test_keep_allowed_currency_2(self):
        self.assertEqual(
            statements.keep_allowed_currency(RECORDS[3:10], ['GBP', 'EUR']),
            [{'cents': 47225,
              'currency': 'EUR',
              'customer': 'umbrella',
              'invoice_id': 'INV-6447',
              'lines': 2,
              'state': 'void'},
             {'cents': 54599,
              'currency': 'GBP',
              'customer': 'globex',
              'invoice_id': 'INV-1734',
              'lines': 1,
              'state': 'paid'},
             {'cents': 39825,
              'currency': 'GBP',
              'customer': 'initech',
              'invoice_id': 'INV-3905',
              'lines': 4,
              'state': 'void'}],
        )

    def test_invoice_ids_by_customer_1(self):
        self.assertEqual(
            statements.invoice_ids_by_customer(RECORDS[3:9]),
            {'acme': ['INV-6733'],
             'globex': ['INV-1734'],
             'hooli': ['INV-5460'],
             'initech': ['INV-3905', 'INV-7043'],
             'umbrella': ['INV-6447']},
        )

    def test_most_lines_1(self):
        self.assertEqual(
            statements.most_lines(RECORDS[1:8], 2),
            ['INV-0023', 'INV-3905'],
        )


if __name__ == "__main__":
    unittest.main()
