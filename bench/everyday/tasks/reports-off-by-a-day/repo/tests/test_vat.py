from datetime import date

from daybook import vat
from daybook.errors import DaybookError

from .helpers import DataCase


class Vat(DataCase):
    def test_rounds_a_half_up(self):
        self.assertEqual(vat.included(107, 700), 7)
        self.assertEqual(vat.included(0, 700), 0)
        self.assertEqual(vat.included(3, 2000), 1)  # 0.5
        self.assertEqual(vat.included(2380, 1900), 380)

    def test_rate_by_trading_day(self):
        rates = vat.load(self.data, "DE")
        self.assertEqual((rates.on(date(2025, 12, 31)), rates.on(date(2026, 1, 1))), (1900, 700))
        with self.assertRaisesRegex(DaybookError, "no VAT rate for DE on 2022-12-31"):
            rates.on(date(2022, 12, 31))

    def test_unknown_country(self):
        with self.assertRaises(DaybookError):
            vat.load(self.data, "FR")
