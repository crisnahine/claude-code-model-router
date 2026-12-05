"""Tests for the records."""
import unittest

from tax.models import Rate, Filing


class RateTest(unittest.TestCase):
    def test_round_trip(self):
        rate = Rate.from_dict({"rate_id": "rat_1", "unknown": 1})
        self.assertEqual(Rate.from_dict(rate.to_dict()), rate)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Rate("rat_1").is_final())


class FilingTest(unittest.TestCase):
    def test_round_trip(self):
        filing = Filing.from_dict({"filing_id": "fil_1", "unknown": 1})
        self.assertEqual(Filing.from_dict(filing.to_dict()), filing)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Filing("fil_1").is_final())


if __name__ == "__main__":
    unittest.main()
