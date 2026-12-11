"""Tests for notify.dispatch."""
import unittest

from notify import dispatch


class DispatchTest(unittest.TestCase):
    def test_deliver_1(self):
        self.assertEqual(
            dispatch.deliver([{'message_id': 'MSG-8946', 'channel': 'fax', 'attempts': 4}, {'message_id': 'MSG-2042', 'channel': 'fax', 'attempts': 1}, {'message_id': 'MSG-1860', 'channel': 'sms', 'attempts': 4}, {'message_id': 'MSG-1108', 'channel': 'email', 'attempts': 4}, {'message_id': 'MSG-1568', 'channel': 'email', 'attempts': 0}]),
            {'failed': ['MSG-8946', 'MSG-2042', 'MSG-1860', 'MSG-1108'], 'sent': ['MSG-1568']},
        )

    def test_deliver_2(self):
        self.assertEqual(
            dispatch.deliver([{'message_id': 'MSG-6121', 'channel': 'fax', 'attempts': 0}, {'message_id': 'MSG-6499', 'channel': 'fax', 'attempts': 0}, {'message_id': 'MSG-7226', 'channel': 'sms', 'attempts': 4}, {'message_id': 'MSG-7406', 'channel': 'push', 'attempts': 1}, {'message_id': 'MSG-9888', 'channel': 'push', 'attempts': 1}], 5),
            {'failed': ['MSG-6121', 'MSG-6499'], 'sent': ['MSG-7226', 'MSG-7406', 'MSG-9888']},
        )


if __name__ == "__main__":
    unittest.main()
