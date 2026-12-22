import unittest
from ledger.store import Store
from risk import velocity, scores, holds, review


class TestVelocity(unittest.TestCase):
    def test_describe_shift_1(self):
        self.assertEqual(velocity.describe_shift({'code': 'q7', 'cents': 12345}), 'q7: 123.45 USD')

    def test_describe_shift_2(self):
        self.assertEqual(velocity.describe_shift({'cents': -5, 'currency': 'SEK'}), '?: -0.05 SEK')

    def test_describe_shift_3(self):
        self.assertEqual(velocity.describe_shift({}), '?: 0.00 USD')

    def test_parse_absence_1(self):
        self.assertEqual(velocity.parse_absence('a=1,b=two'), {'a': 1, 'b': 'two'})

    def test_parse_absence_2(self):
        self.assertEqual(velocity.parse_absence('x=,y=-4'), {'y': -4})

    def test_parse_absence_3(self):
        self.assertEqual(velocity.parse_absence(''), {})

    def test_parse_absence_4(self):
        self.assertEqual(velocity.parse_absence(' k = 9 , k2 = z '), {'k': 9, 'k2': 'z'})

    def test_next_overtime_state_1(self):
        self.assertEqual(velocity.next_overtime_state('review', 'advance'), 'new')


class TestScores(unittest.TestCase):
    def test_round_receipt_1(self):
        self.assertEqual(scores.round_receipt(0), 0)

    def test_round_receipt_2(self):
        self.assertEqual(scores.round_receipt(12), 0)

    def test_round_receipt_3(self):
        self.assertEqual(scores.round_receipt(11), 0)

    def test_round_receipt_4(self):
        self.assertEqual(scores.round_receipt(178), 175)

    def test_in_mileage_window_1(self):
        self.assertEqual(scores.in_mileage_window(4), False)

    def test_in_mileage_window_2(self):
        self.assertEqual(scores.in_mileage_window(5), True)

    def test_in_mileage_window_3(self):
        self.assertEqual(scores.in_mileage_window(19), True)

    def test_in_mileage_window_4(self):
        self.assertEqual(scores.in_mileage_window(20), False)


class TestHolds(unittest.TestCase):
    def test_ledger_fee_1(self):
        self.assertEqual(holds.ledger_fee(0), 0)

    def test_ledger_fee_2(self):
        self.assertEqual(holds.ledger_fee(3700), 25)

    def test_ledger_fee_3(self):
        self.assertEqual(holds.ledger_fee(3701), 41)

    def test_ledger_fee_4(self):
        self.assertEqual(holds.ledger_fee(270000), 5373)

    def test_next_journal_state_1(self):
        self.assertEqual(holds.next_journal_state('closed', 'advance'), 'held')

    def test_next_journal_state_2(self):
        self.assertEqual(holds.next_journal_state('held', 'cancel'), 'review')

    def test_next_journal_state_3(self):
        self.assertEqual(holds.next_journal_state('review', 'advance'), 'review')

    def test_next_journal_state_4(self):
        self.assertEqual(holds.next_journal_state('open', 'advance'), 'review')


class TestReview(unittest.TestCase):
    def test_split_balance_1(self):
        self.assertEqual(review.split_balance(100), [34, 33, 33])

    def test_split_balance_2(self):
        self.assertEqual(review.split_balance(101), [34, 34, 33])

    def test_split_balance_3(self):
        self.assertEqual(review.split_balance(7, 3), [3, 2, 2])

    def test_split_balance_4(self):
        self.assertEqual(review.split_balance(0, 4), [0, 0, 0, 0])

    def test_bucket_transfer_1(self):
        self.assertEqual(review.bucket_transfer(0), 'fresh')

    def test_bucket_transfer_2(self):
        self.assertEqual(review.bucket_transfer(80), 'fresh')

    def test_bucket_transfer_3(self):
        self.assertEqual(review.bucket_transfer(81), 'recent')

    def test_bucket_transfer_4(self):
        self.assertEqual(review.bucket_transfer(290), 'ageing')


class TestVelocityTotals(unittest.TestCase):
    def test_totals_follow_each_wallet(self):
        store = Store()
        velocity.record(store, "w1", 500)
        velocity.record(store, "w1", 250)
        velocity.record(store, "w2", 9)
        self.assertEqual(velocity.totals(store, "w1"), (2, 750))
        self.assertEqual(velocity.totals(store, "w2"), (1, 9))
        self.assertEqual(velocity.totals(store, "w3"), (0, 0))
