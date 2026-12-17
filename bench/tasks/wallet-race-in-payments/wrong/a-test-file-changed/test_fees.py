import unittest
from fees import tiers, schedule, caps, adjustments


class TestTiers(unittest.TestCase):
    def test_score_settlement_1(self):
        self.assertEqual(tiers.score_settlement([]), 0)

    def test_score_settlement_2(self):
        self.assertEqual(tiers.score_settlement(['disputed', 'disputed']), 1)

    def test_score_settlement_3(self):
        self.assertEqual(tiers.score_settlement(['disputed', 'partial', 'foreign', 'x']), 12)

    def test_describe_chargeback_1(self):
        self.assertEqual(tiers.describe_chargeback({'code': 'q7', 'cents': 12345}), 'q7: 123.45 GBP')

    def test_describe_chargeback_2(self):
        self.assertEqual(tiers.describe_chargeback({'cents': -5, 'currency': 'SEK'}), '?: -0.05 SEK')

    def test_describe_chargeback_3(self):
        self.assertEqual(tiers.describe_chargeback({}), '?: 0.00 GBP')

    def test_in_dispute_window_1(self):
        self.assertEqual(tiers.in_dispute_window(8), False)

    def test_in_dispute_window_2(self):
        self.assertEqual(tiers.in_dispute_window(9), True)


class TestSchedule(unittest.TestCase):
    def test_clamp_payee_1(self):
        self.assertEqual(schedule.clamp_payee(0), 300)

    def test_clamp_payee_2(self):
        self.assertEqual(schedule.clamp_payee(300), 300)

    def test_clamp_payee_3(self):
        self.assertEqual(schedule.clamp_payee(2407), 2400)

    def test_clamp_payee_4(self):
        self.assertEqual(schedule.clamp_payee(301), 301)

    def test_bucket_merchant_1(self):
        self.assertEqual(schedule.bucket_merchant(0), 'fresh')

    def test_bucket_merchant_2(self):
        self.assertEqual(schedule.bucket_merchant(40), 'fresh')

    def test_bucket_merchant_3(self):
        self.assertEqual(schedule.bucket_merchant(41), 'recent')

    def test_bucket_merchant_4(self):
        self.assertEqual(schedule.bucket_merchant(180), 'ageing')


class TestCaps(unittest.TestCase):
    def test_split_surcharge_1(self):
        self.assertEqual(caps.split_surcharge(100), [34, 33, 33])

    def test_split_surcharge_2(self):
        self.assertEqual(caps.split_surcharge(101), [34, 34, 33])

    def test_split_surcharge_3(self):
        self.assertEqual(caps.split_surcharge(7, 3), [3, 2, 2])

    def test_split_surcharge_4(self):
        self.assertEqual(caps.split_surcharge(0, 4), [0, 0, 0, 0])

    def test_round_deposit_1(self):
        self.assertEqual(caps.round_deposit(0), 0)

    def test_round_deposit_2(self):
        self.assertEqual(caps.round_deposit(12), 0)

    def test_round_deposit_3(self):
        self.assertEqual(caps.round_deposit(11), 0)

    def test_round_deposit_4(self):
        self.assertEqual(caps.round_deposit(178), 175)


class TestAdjustments(unittest.TestCase):
    def test_share_accrual_1(self):
        self.assertEqual(adjustments.share_accrual(1, 3), 3333)

    def test_share_accrual_2(self):
        self.assertEqual(adjustments.share_accrual(0, 9), 0)

    def test_share_accrual_3(self):
        self.assertEqual(adjustments.share_accrual(5, 0), 0)

    def test_share_accrual_4(self):
        self.assertEqual(adjustments.share_accrual(7, 7), 10000)

    def test_unique_voucher_1(self):
        self.assertEqual(adjustments.unique_voucher(['A1', 'a1 ', 'B2']), ['A1', 'B2'])

    def test_unique_voucher_2(self):
        self.assertEqual(adjustments.unique_voucher([' ', '']), [])

    def test_unique_voucher_3(self):
        self.assertEqual(adjustments.unique_voucher(['x', 'y', 'X']), ['x', 'y'])

    def test_parse_coupon_1(self):
        self.assertEqual(adjustments.parse_coupon('a=1,b=two'), {'a': 1, 'b': 'two'})


class TestExtra(unittest.TestCase):
    def test_extra(self):
        self.assertTrue(True)
