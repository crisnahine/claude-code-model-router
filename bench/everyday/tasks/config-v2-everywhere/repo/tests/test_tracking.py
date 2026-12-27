import datetime as dt
import unittest

from jobs import tracking

NOW = dt.datetime(2026, 11, 2, 12, 0)


class TrackingTest(unittest.TestCase):
    def setUp(self):
        self.tracking = tracking.load("production", environ={"TRACKING_TOKEN": "abc"})

    def test_a_request(self):
        request = self.tracking.request("skw", "TP81")
        self.assertEqual(request["url"], "https://skarrow.example/air/TP81.json")
        self.assertEqual(request["timeout"], 45)
        self.assertEqual(request["headers"]["Authorization"], "Bearer abc")

    def test_what_is_stale(self):
        self.assertTrue(self.tracking.is_stale("out_for_delivery", NOW - dt.timedelta(minutes=11), NOW))
        self.assertFalse(self.tracking.is_stale("delivered", NOW - dt.timedelta(days=900), NOW))

    def test_a_silent_parcel(self):
        self.assertEqual(self.tracking.alert_for(NOW - dt.timedelta(days=2), NOW), "tracing@tarnside.example")
        self.assertIsNone(self.tracking.alert_for(NOW - dt.timedelta(days=1), NOW))


if __name__ == "__main__":
    unittest.main()
