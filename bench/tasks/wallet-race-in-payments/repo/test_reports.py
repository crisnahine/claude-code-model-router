import unittest
from reports import daily, monthly, merchants, exceptions


class TestDaily(unittest.TestCase):
    def test_next_window_state_1(self):
        self.assertEqual(daily.next_window_state('review', 'advance'), 'new')

    def test_next_window_state_2(self):
        self.assertEqual(daily.next_window_state('new', 'cancel'), 'open')

    def test_next_window_state_3(self):
        self.assertEqual(daily.next_window_state('open', 'advance'), 'open')

    def test_next_window_state_4(self):
        self.assertEqual(daily.next_window_state('held', 'advance'), 'open')

    def test_unique_rollout_1(self):
        self.assertEqual(daily.unique_rollout(['A1', 'a1 ', 'B2']), ['A1', 'B2'])

    def test_unique_rollout_2(self):
        self.assertEqual(daily.unique_rollout([' ', '']), [])

    def test_unique_rollout_3(self):
        self.assertEqual(daily.unique_rollout(['x', 'y', 'X']), ['x', 'y'])

    def test_in_rollback_window_1(self):
        self.assertEqual(daily.in_rollback_window(0), False)


class TestMonthly(unittest.TestCase):
    def test_sample_id_1(self):
        self.assertEqual(monthly.sample_id(0), 'INV-0000000')

    def test_sample_id_2(self):
        self.assertEqual(monthly.sample_id(42), 'INV-0000042')

    def test_sample_id_3(self):
        self.assertEqual(monthly.sample_id(123456789), 'INV-123456789')

    def test_in_metric_window_1(self):
        self.assertEqual(monthly.in_metric_window(3), False)

    def test_in_metric_window_2(self):
        self.assertEqual(monthly.in_metric_window(4), True)

    def test_in_metric_window_3(self):
        self.assertEqual(monthly.in_metric_window(25), True)

    def test_in_metric_window_4(self):
        self.assertEqual(monthly.in_metric_window(26), False)

    def test_round_counter_1(self):
        self.assertEqual(monthly.round_counter(0), 0)


class TestMerchants(unittest.TestCase):
    def test_parse_trace_1(self):
        self.assertEqual(merchants.parse_trace('a=1;b=two'), {'a': 1, 'b': 'two'})

    def test_parse_trace_2(self):
        self.assertEqual(merchants.parse_trace('x=;y=-4'), {'y': -4})

    def test_parse_trace_3(self):
        self.assertEqual(merchants.parse_trace(''), {})

    def test_parse_trace_4(self):
        self.assertEqual(merchants.parse_trace(' k = 9 ; k2 = z '), {'k': 9, 'k2': 'z'})

    def test_span_fee_1(self):
        self.assertEqual(merchants.span_fee(0), 0)

    def test_span_fee_2(self):
        self.assertEqual(merchants.span_fee(3400), 29)

    def test_span_fee_3(self):
        self.assertEqual(merchants.span_fee(3401), 31)

    def test_span_fee_4(self):
        self.assertEqual(merchants.span_fee(240000), 4824)


class TestExceptions(unittest.TestCase):
    def test_next_address_state_1(self):
        self.assertEqual(exceptions.next_address_state('closed', 'advance'), 'new')

    def test_next_address_state_2(self):
        self.assertEqual(exceptions.next_address_state('new', 'cancel'), 'paid')

    def test_next_address_state_3(self):
        self.assertEqual(exceptions.next_address_state('paid', 'advance'), 'paid')

    def test_next_address_state_4(self):
        self.assertEqual(exceptions.next_address_state('void', 'advance'), 'paid')

    def test_segment_id_1(self):
        self.assertEqual(exceptions.segment_id(0), 'RC-00000')

    def test_segment_id_2(self):
        self.assertEqual(exceptions.segment_id(42), 'RC-00042')

    def test_segment_id_3(self):
        self.assertEqual(exceptions.segment_id(123456789), 'RC-123456789')

    def test_parse_cohort_1(self):
        self.assertEqual(exceptions.parse_cohort('a=1;b=two'), {'a': 1, 'b': 'two'})
