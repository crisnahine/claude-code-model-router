"""Tests for the records."""
import unittest

from reviews.models import Review, Report


class ReviewTest(unittest.TestCase):
    def test_round_trip(self):
        review = Review.from_dict({"review_id": "rev_1", "unknown": 1})
        self.assertEqual(Review.from_dict(review.to_dict()), review)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Review("rev_1").is_final())


class ReportTest(unittest.TestCase):
    def test_round_trip(self):
        report = Report.from_dict({"report_id": "rep_1", "unknown": 1})
        self.assertEqual(Report.from_dict(report.to_dict()), report)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Report("rep_1").is_final())


if __name__ == "__main__":
    unittest.main()
