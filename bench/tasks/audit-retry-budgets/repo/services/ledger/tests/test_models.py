"""Tests for the records."""
import unittest

from ledger.models import Entry, Period


class EntryTest(unittest.TestCase):
    def test_round_trip(self):
        entry = Entry.from_dict({"entry_id": "ent_1", "unknown": 1})
        self.assertEqual(Entry.from_dict(entry.to_dict()), entry)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Entry("ent_1").is_final())


class PeriodTest(unittest.TestCase):
    def test_round_trip(self):
        period = Period.from_dict({"period_id": "per_1", "unknown": 1})
        self.assertEqual(Period.from_dict(period.to_dict()), period)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Period("per_1").is_final())


if __name__ == "__main__":
    unittest.main()
