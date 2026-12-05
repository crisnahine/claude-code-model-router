"""Tests for billing.dunning."""
import unittest

from billing import dunning

RECORDS = [{'invoice_id': 'INV-3532',
            'customer': 'umbrella',
            'lines': 6,
            'cents': 34600,
            'state': 'open',
            'currency': 'USD'},
           {'invoice_id': 'INV-3690',
            'customer': 'acme',
            'lines': 5,
            'cents': 35150,
            'state': 'paid',
            'currency': 'GBP'},
           {'invoice_id': 'INV-0804',
            'customer': 'umbrella',
            'lines': 9,
            'cents': 17399,
            'state': 'overdue',
            'currency': 'EUR'},
           {'invoice_id': 'INV-9507',
            'customer': 'initech',
            'lines': 4,
            'cents': 29225,
            'state': 'void',
            'currency': 'GBP'},
           {'invoice_id': 'INV-7142',
            'customer': 'globex',
            'lines': 9,
            'cents': 6150,
            'state': 'open',
            'currency': 'GBP'},
           {'invoice_id': 'INV-4528',
            'customer': 'acme',
            'lines': 4,
            'cents': 2700,
            'state': 'void',
            'currency': 'GBP'},
           {'invoice_id': 'INV-8731',
            'customer': 'hooli',
            'lines': 8,
            'cents': 47300,
            'state': 'paid',
            'currency': 'EUR'},
           {'invoice_id': 'INV-5299',
            'customer': 'acme',
            'lines': 2,
            'cents': 41599,
            'state': 'void',
            'currency': 'GBP'},
           {'invoice_id': 'INV-5281',
            'customer': 'hooli',
            'lines': 7,
            'cents': 52100,
            'state': 'open',
            'currency': 'GBP'},
           {'invoice_id': 'INV-6736',
            'customer': 'globex',
            'lines': 4,
            'cents': 16150,
            'state': 'overdue',
            'currency': 'EUR'}]


class DunningTest(unittest.TestCase):
    def test_invoice_ids_by_customer_1(self):
        self.assertEqual(
            dunning.invoice_ids_by_customer(RECORDS[2:9]),
            {'acme': ['INV-4528', 'INV-5299'],
             'globex': ['INV-7142'],
             'hooli': ['INV-8731', 'INV-5281'],
             'initech': ['INV-9507'],
             'umbrella': ['INV-0804']},
        )

    def test_apply_updates_1(self):
        self.assertEqual(
            dunning.apply_updates(RECORDS[1:7], [{'invoice_id': 'INV-7142', 'cents': 6650}, {'invoice_id': 'INV-0000', 'lines': 1}]),
            [{'cents': 35150,
              'currency': 'GBP',
              'customer': 'acme',
              'invoice_id': 'INV-3690',
              'lines': 5,
              'state': 'paid'},
             {'cents': 17399,
              'currency': 'EUR',
              'customer': 'umbrella',
              'invoice_id': 'INV-0804',
              'lines': 9,
              'state': 'overdue'},
             {'cents': 29225,
              'currency': 'GBP',
              'customer': 'initech',
              'invoice_id': 'INV-9507',
              'lines': 4,
              'state': 'void'},
             {'cents': 6650,
              'currency': 'GBP',
              'customer': 'globex',
              'invoice_id': 'INV-7142',
              'lines': 9,
              'state': 'open'},
             {'cents': 2700,
              'currency': 'GBP',
              'customer': 'acme',
              'invoice_id': 'INV-4528',
              'lines': 4,
              'state': 'void'},
             {'cents': 47300,
              'currency': 'EUR',
              'customer': 'hooli',
              'invoice_id': 'INV-8731',
              'lines': 8,
              'state': 'paid'}],
        )

    def test_review_state_1(self):
        self.assertEqual(
            dunning.review_state(RECORDS[0:9]),
            7,
        )

    def test_review_state_2(self):
        self.assertEqual(
            dunning.review_state(RECORDS[1:10]),
            7,
        )

    def test_customer_summary_1(self):
        self.assertEqual(
            dunning.customer_summary(RECORDS[0:10], 'hooli'),
            {'average': 49700.0, 'count': 2},
        )

    def test_customer_summary_2(self):
        self.assertEqual(
            dunning.customer_summary(RECORDS[1:9], 'nobody'),
            {'average': 0, 'count': 0},
        )

    def test_flag_overdue_1(self):
        self.assertEqual(
            dunning.flag_overdue(RECORDS[1:6], 'ops', 'duplicate'),
            1,
        )

    def test_flag_overdue_2(self):
        self.assertEqual(
            dunning.flag_overdue(RECORDS[3:10], 'sam', 'duplicate'),
            1,
        )

    def test_page_of_invoices_1(self):
        self.assertEqual(
            dunning.page_of_invoices(RECORDS[3:7], 1, 2),
            {'items': ['INV-9507', 'INV-7142'], 'more': True},
        )


if __name__ == "__main__":
    unittest.main()
