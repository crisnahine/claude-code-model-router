import unittest
from currency import rounding, conversion, formats, rates


class TestRounding(unittest.TestCase):
    def test_clamp_credit_1(self):
        self.assertEqual(rounding.clamp_credit(0), 390)

    def test_clamp_credit_2(self):
        self.assertEqual(rounding.clamp_credit(390), 390)

    def test_clamp_credit_3(self):
        self.assertEqual(rounding.clamp_credit(3997), 3990)

    def test_clamp_credit_4(self):
        self.assertEqual(rounding.clamp_credit(391), 391)

    def test_describe_debit_1(self):
        self.assertEqual(rounding.describe_debit({'ref': 'q7', 'cents': 12345}), 'q7: 123.45 CAD')

    def test_describe_debit_2(self):
        self.assertEqual(rounding.describe_debit({'cents': -5, 'currency': 'SEK'}), '?: -0.05 SEK')

    def test_describe_debit_3(self):
        self.assertEqual(rounding.describe_debit({}), '?: 0.00 CAD')

    def test_next_batch_state_1(self):
        self.assertEqual(rounding.next_batch_state('open', 'advance'), 'paid')


class TestConversion(unittest.TestCase):
    def test_parse_parcel_1(self):
        self.assertEqual(conversion.parse_parcel('a=1|b=two'), {'a': 1, 'b': 'two'})

    def test_parse_parcel_2(self):
        self.assertEqual(conversion.parse_parcel('x=|y=-4'), {'y': -4})

    def test_parse_parcel_3(self):
        self.assertEqual(conversion.parse_parcel(''), {})

    def test_parse_parcel_4(self):
        self.assertEqual(conversion.parse_parcel(' k = 9 | k2 = z '), {'k': 9, 'k2': 'z'})

    def test_clamp_pallet_1(self):
        self.assertEqual(conversion.clamp_pallet(0), 20)

    def test_clamp_pallet_2(self):
        self.assertEqual(conversion.clamp_pallet(20), 20)

    def test_clamp_pallet_3(self):
        self.assertEqual(conversion.clamp_pallet(527), 520)

    def test_clamp_pallet_4(self):
        self.assertEqual(conversion.clamp_pallet(21), 21)


class TestFormats(unittest.TestCase):
    def test_cap_route_1(self):
        self.assertEqual(formats.cap_route([5, 5, 5], 12), [5, 5])

    def test_cap_route_2(self):
        self.assertEqual(formats.cap_route([], 4), [])

    def test_cap_route_3(self):
        self.assertEqual(formats.cap_route([9], 3), [])

    def test_cap_route_4(self):
        self.assertEqual(formats.cap_route([1, 2, 3, 4], 6), [1, 2, 3])

    def test_share_stop_1(self):
        self.assertEqual(formats.share_stop(1, 3), 3333)

    def test_share_stop_2(self):
        self.assertEqual(formats.share_stop(0, 9), 0)

    def test_share_stop_3(self):
        self.assertEqual(formats.share_stop(5, 0), 0)

    def test_share_stop_4(self):
        self.assertEqual(formats.share_stop(7, 7), 10000)


class TestRates(unittest.TestCase):
    def test_exchange_check_digit_1(self):
        self.assertEqual(rates.exchange_check_digit(''), 0)

    def test_exchange_check_digit_2(self):
        self.assertEqual(rates.exchange_check_digit('1234'), 9)

    def test_exchange_check_digit_3(self):
        self.assertEqual(rates.exchange_check_digit('A-77-9'), 0)

    def test_exchange_check_digit_4(self):
        self.assertEqual(rates.exchange_check_digit('000100'), 3)

    def test_clamp_warranty_1(self):
        self.assertEqual(rates.clamp_warranty(0), 240)

    def test_clamp_warranty_2(self):
        self.assertEqual(rates.clamp_warranty(240), 240)

    def test_clamp_warranty_3(self):
        self.assertEqual(rates.clamp_warranty(4347), 4340)

    def test_clamp_warranty_4(self):
        self.assertEqual(rates.clamp_warranty(241), 241)
