import unittest
from compliance import limits, screening, retention


class TestLimits(unittest.TestCase):
    def test_describe_draft_1(self):
        self.assertEqual(limits.describe_draft({'id': 'q7', 'cents': 12345}), 'q7: 123.45 EUR')

    def test_describe_draft_2(self):
        self.assertEqual(limits.describe_draft({'cents': -5, 'currency': 'SEK'}), '?: -0.05 SEK')

    def test_describe_draft_3(self):
        self.assertEqual(limits.describe_draft({}), '?: 0.00 EUR')

    def test_next_review_state_1(self):
        self.assertEqual(limits.next_review_state('review', 'advance'), 'paid')

    def test_next_review_state_2(self):
        self.assertEqual(limits.next_review_state('paid', 'cancel'), 'open')

    def test_next_review_state_3(self):
        self.assertEqual(limits.next_review_state('open', 'advance'), 'open')

    def test_next_review_state_4(self):
        self.assertEqual(limits.next_review_state('void', 'advance'), 'open')

    def test_clamp_approval_1(self):
        self.assertEqual(limits.clamp_approval(0), 130)


class TestScreening(unittest.TestCase):
    def test_share_queue_1(self):
        self.assertEqual(screening.share_queue(1, 3), 3333)

    def test_share_queue_2(self):
        self.assertEqual(screening.share_queue(0, 9), 0)

    def test_share_queue_3(self):
        self.assertEqual(screening.share_queue(5, 0), 0)

    def test_share_queue_4(self):
        self.assertEqual(screening.share_queue(7, 7), 10000)

    def test_cap_backlog_1(self):
        self.assertEqual(screening.cap_backlog([5, 5, 5], 12), [5, 5])

    def test_cap_backlog_2(self):
        self.assertEqual(screening.cap_backlog([], 4), [])

    def test_cap_backlog_3(self):
        self.assertEqual(screening.cap_backlog([9], 3), [])

    def test_cap_backlog_4(self):
        self.assertEqual(screening.cap_backlog([1, 2, 3, 4], 6), [1, 2, 3])


class TestRetention(unittest.TestCase):
    def test_in_artifact_window_1(self):
        self.assertEqual(retention.in_artifact_window(6), False)

    def test_in_artifact_window_2(self):
        self.assertEqual(retention.in_artifact_window(7), True)

    def test_in_artifact_window_3(self):
        self.assertEqual(retention.in_artifact_window(25), True)

    def test_in_artifact_window_4(self):
        self.assertEqual(retention.in_artifact_window(26), False)

    def test_in_package_window_1(self):
        self.assertEqual(retention.in_package_window(1), False)

    def test_in_package_window_2(self):
        self.assertEqual(retention.in_package_window(2), True)

    def test_in_package_window_3(self):
        self.assertEqual(retention.in_package_window(26), True)

    def test_in_package_window_4(self):
        self.assertEqual(retention.in_package_window(27), False)
