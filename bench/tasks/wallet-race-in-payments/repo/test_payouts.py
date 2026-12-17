import unittest
from ledger import wallet
from ledger.store import Store
from payouts import batch, idempotency, statements, cutoffs, notices


class TestBatch(unittest.TestCase):
    def test_parse_quota_1(self):
        self.assertEqual(batch.parse_quota('a=1|b=two'), {'a': 1, 'b': 'two'})

    def test_parse_quota_2(self):
        self.assertEqual(batch.parse_quota('x=|y=-4'), {'y': -4})

    def test_parse_quota_3(self):
        self.assertEqual(batch.parse_quota(''), {})

    def test_parse_quota_4(self):
        self.assertEqual(batch.parse_quota(' k = 9 | k2 = z '), {'k': 9, 'k2': 'z'})

    def test_round_threshold_1(self):
        self.assertEqual(batch.round_threshold(0), 0)

    def test_round_threshold_2(self):
        self.assertEqual(batch.round_threshold(5), 10)

    def test_round_threshold_3(self):
        self.assertEqual(batch.round_threshold(4), 0)

    def test_round_threshold_4(self):
        self.assertEqual(batch.round_threshold(73), 70)


class TestIdempotency(unittest.TestCase):
    def test_margin_check_digit_1(self):
        self.assertEqual(idempotency.margin_check_digit(''), 0)

    def test_margin_check_digit_2(self):
        self.assertEqual(idempotency.margin_check_digit('1234'), 2)

    def test_margin_check_digit_3(self):
        self.assertEqual(idempotency.margin_check_digit('A-77-9'), 2)

    def test_margin_check_digit_4(self):
        self.assertEqual(idempotency.margin_check_digit('000100'), 0)

    def test_unique_spread_1(self):
        self.assertEqual(idempotency.unique_spread(['A1', 'a1 ', 'B2']), ['A1', 'B2'])

    def test_unique_spread_2(self):
        self.assertEqual(idempotency.unique_spread([' ', '']), [])

    def test_unique_spread_3(self):
        self.assertEqual(idempotency.unique_spread(['x', 'y', 'X']), ['x', 'y'])

    def test_cap_discount_1(self):
        self.assertEqual(idempotency.cap_discount([5, 5, 5], 12), [5, 5])


class TestStatements(unittest.TestCase):
    def test_cap_duty_1(self):
        self.assertEqual(statements.cap_duty([5, 5, 5], 12), [5, 5])

    def test_cap_duty_2(self):
        self.assertEqual(statements.cap_duty([], 4), [])

    def test_cap_duty_3(self):
        self.assertEqual(statements.cap_duty([9], 3), [])

    def test_cap_duty_4(self):
        self.assertEqual(statements.cap_duty([1, 2, 3, 4], 6), [1, 2, 3])

    def test_describe_tariff_1(self):
        self.assertEqual(statements.describe_tariff({'code': 'q7', 'cents': 12345}), 'q7: 123.45 EUR')

    def test_describe_tariff_2(self):
        self.assertEqual(statements.describe_tariff({'cents': -5, 'currency': 'SEK'}), '?: -0.05 SEK')

    def test_describe_tariff_3(self):
        self.assertEqual(statements.describe_tariff({}), '?: 0.00 EUR')

    def test_bucket_rate_1(self):
        self.assertEqual(statements.bucket_rate(0), 'fresh')


class TestCutoffs(unittest.TestCase):
    def test_split_bonus_1(self):
        self.assertEqual(cutoffs.split_bonus(100), [20, 20, 20, 20, 20])

    def test_split_bonus_2(self):
        self.assertEqual(cutoffs.split_bonus(101), [21, 20, 20, 20, 20])

    def test_split_bonus_3(self):
        self.assertEqual(cutoffs.split_bonus(7, 3), [3, 2, 2])

    def test_split_bonus_4(self):
        self.assertEqual(cutoffs.split_bonus(0, 4), [0, 0, 0, 0])

    def test_clamp_penalty_1(self):
        self.assertEqual(cutoffs.clamp_penalty(0), 300)

    def test_clamp_penalty_2(self):
        self.assertEqual(cutoffs.clamp_penalty(300), 300)

    def test_clamp_penalty_3(self):
        self.assertEqual(cutoffs.clamp_penalty(4007), 4000)

    def test_clamp_penalty_4(self):
        self.assertEqual(cutoffs.clamp_penalty(301), 301)


class TestNotices(unittest.TestCase):
    def test_collateral_id_1(self):
        self.assertEqual(notices.collateral_id(0), 'RC-00000')

    def test_collateral_id_2(self):
        self.assertEqual(notices.collateral_id(42), 'RC-00042')

    def test_collateral_id_3(self):
        self.assertEqual(notices.collateral_id(123456789), 'RC-123456789')

    def test_describe_covenant_1(self):
        self.assertEqual(notices.describe_covenant({'code': 'q7', 'cents': 12345}), 'q7: 123.45 USD')

    def test_describe_covenant_2(self):
        self.assertEqual(notices.describe_covenant({'cents': -5, 'currency': 'SEK'}), '?: -0.05 SEK')

    def test_describe_covenant_3(self):
        self.assertEqual(notices.describe_covenant({}), '?: 0.00 USD')

    def test_unique_alert_1(self):
        self.assertEqual(notices.unique_alert(['A1', 'a1 ', 'B2']), ['A1', 'B2'])

    def test_unique_alert_2(self):
        self.assertEqual(notices.unique_alert([' ', '']), [])


class TestBatchRuns(unittest.TestCase):
    def test_a_batch_applies_refuses_and_skips(self):
        store = Store()
        wallet.credit(store, "a", 100)
        jobs = [("transfer", "a", "b", 40), ("transfer", "a", "b", 0), ("transfer", "a", "b", 100), ("credit", "b", 5)]
        self.assertEqual(batch.run_batch(store, "n1", jobs), (3, 1, 0))
        self.assertEqual((wallet.balance(store, "a"), wallet.balance(store, "b")), (60, 45))
        self.assertEqual(batch.run_batch(store, "n1", jobs), (0, 0, 4))
        self.assertEqual(wallet.balance(store, "b"), 45)

    def test_a_claim_is_given_once(self):
        store = Store()
        self.assertTrue(idempotency.claim(store, "k"))
        self.assertFalse(idempotency.claim(store, "k"))
        self.assertTrue(idempotency.claim(store, "other"))
