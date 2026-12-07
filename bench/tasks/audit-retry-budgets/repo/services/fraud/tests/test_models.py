"""Tests for the records."""
import unittest

from fraud.models import Assessment, Case


class AssessmentTest(unittest.TestCase):
    def test_round_trip(self):
        assessment = Assessment.from_dict({"assessment_id": "ass_1", "unknown": 1})
        self.assertEqual(Assessment.from_dict(assessment.to_dict()), assessment)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Assessment("ass_1").is_final())


class CaseTest(unittest.TestCase):
    def test_round_trip(self):
        case = Case.from_dict({"case_id": "cas_1", "unknown": 1})
        self.assertEqual(Case.from_dict(case.to_dict()), case)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Case("cas_1").is_final())


if __name__ == "__main__":
    unittest.main()
