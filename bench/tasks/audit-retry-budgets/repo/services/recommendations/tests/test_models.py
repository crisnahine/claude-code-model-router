"""Tests for the records."""
import unittest

from recommendations.models import Feed, Experiment


class FeedTest(unittest.TestCase):
    def test_round_trip(self):
        feed = Feed.from_dict({"feed_id": "fee_1", "unknown": 1})
        self.assertEqual(Feed.from_dict(feed.to_dict()), feed)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Feed("fee_1").is_final())


class ExperimentTest(unittest.TestCase):
    def test_round_trip(self):
        experiment = Experiment.from_dict({"experiment_id": "exp_1", "unknown": 1})
        self.assertEqual(Experiment.from_dict(experiment.to_dict()), experiment)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Experiment("exp_1").is_final())


if __name__ == "__main__":
    unittest.main()
