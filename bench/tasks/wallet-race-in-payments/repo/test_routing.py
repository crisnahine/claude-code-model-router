import unittest
from ledger.store import Store
from routing import lanes, sequence, windows, retries


class TestLanes(unittest.TestCase):
    def test_share_quote_1(self):
        self.assertEqual(lanes.share_quote(1, 3), 3333)

    def test_share_quote_2(self):
        self.assertEqual(lanes.share_quote(0, 9), 0)

    def test_share_quote_3(self):
        self.assertEqual(lanes.share_quote(5, 0), 0)

    def test_share_quote_4(self):
        self.assertEqual(lanes.share_quote(7, 7), 10000)

    def test_describe_renewal_1(self):
        self.assertEqual(lanes.describe_renewal({'id': 'q7', 'cents': 12345}), 'q7: 123.45 CAD')

    def test_describe_renewal_2(self):
        self.assertEqual(lanes.describe_renewal({'cents': -5, 'currency': 'SEK'}), '?: -0.05 SEK')

    def test_describe_renewal_3(self):
        self.assertEqual(lanes.describe_renewal({}), '?: 0.00 CAD')

    def test_parse_lapse_1(self):
        self.assertEqual(lanes.parse_lapse('a=1,b=two'), {'a': 1, 'b': 'two'})


class TestSequence(unittest.TestCase):
    def test_round_seat_1(self):
        self.assertEqual(sequence.round_seat(0), 0)

    def test_round_seat_2(self):
        self.assertEqual(sequence.round_seat(25), 50)

    def test_round_seat_3(self):
        self.assertEqual(sequence.round_seat(24), 0)

    def test_round_seat_4(self):
        self.assertEqual(sequence.round_seat(353), 350)

    def test_clamp_licence_1(self):
        self.assertEqual(sequence.clamp_licence(0), 80)

    def test_clamp_licence_2(self):
        self.assertEqual(sequence.clamp_licence(80), 80)

    def test_clamp_licence_3(self):
        self.assertEqual(sequence.clamp_licence(887), 880)

    def test_clamp_licence_4(self):
        self.assertEqual(sequence.clamp_licence(81), 81)


class TestWindows(unittest.TestCase):
    def test_trial_fee_1(self):
        self.assertEqual(windows.trial_fee(0), 0)

    def test_trial_fee_2(self):
        self.assertEqual(windows.trial_fee(3500), 13)

    def test_trial_fee_3(self):
        self.assertEqual(windows.trial_fee(3501), 53)

    def test_trial_fee_4(self):
        self.assertEqual(windows.trial_fee(180000), 3672)

    def test_upgrade_fee_1(self):
        self.assertEqual(windows.upgrade_fee(0), 0)

    def test_upgrade_fee_2(self):
        self.assertEqual(windows.upgrade_fee(900), 6)

    def test_upgrade_fee_3(self):
        self.assertEqual(windows.upgrade_fee(901), 10)

    def test_upgrade_fee_4(self):
        self.assertEqual(windows.upgrade_fee(120000), 2256)


class TestRetries(unittest.TestCase):
    def test_parse_resume_1(self):
        self.assertEqual(retries.parse_resume('a=1|b=two'), {'a': 1, 'b': 'two'})

    def test_parse_resume_2(self):
        self.assertEqual(retries.parse_resume('x=|y=-4'), {'y': -4})

    def test_parse_resume_3(self):
        self.assertEqual(retries.parse_resume(''), {})

    def test_parse_resume_4(self):
        self.assertEqual(retries.parse_resume(' k = 9 | k2 = z '), {'k': 9, 'k2': 'z'})

    def test_split_schedule_1(self):
        self.assertEqual(retries.split_schedule(100), [34, 33, 33])

    def test_split_schedule_2(self):
        self.assertEqual(retries.split_schedule(101), [34, 34, 33])

    def test_split_schedule_3(self):
        self.assertEqual(retries.split_schedule(7, 3), [3, 2, 2])

    def test_split_schedule_4(self):
        self.assertEqual(retries.split_schedule(0, 4), [0, 0, 0, 0])


class TestSequenceNumbers(unittest.TestCase):
    def test_numbers_count_up_per_lane(self):
        store = Store()
        self.assertEqual([sequence.next_number(store, "a") for _ in range(3)], [1, 2, 3])
        self.assertEqual(sequence.next_number(store, "b"), 1)
        self.assertEqual(sequence.peek_number(store, "a"), 3)
        self.assertEqual(sequence.peek_number(store, "c"), 0)
