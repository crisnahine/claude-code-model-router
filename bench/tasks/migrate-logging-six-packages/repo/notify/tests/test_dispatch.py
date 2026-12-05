"""Tests for notify.dispatch."""
import unittest

from notify import dispatch

RECORDS = [{'message_id': 'MSG-8062',
            'recipient': 'ben',
            'attempts': 7,
            'size_bytes': 7300,
            'status': 'failed',
            'channel': 'email'},
           {'message_id': 'MSG-7593',
            'recipient': 'dara',
            'attempts': 9,
            'size_bytes': 48050,
            'status': 'muted',
            'channel': 'email'},
           {'message_id': 'MSG-7903',
            'recipient': 'chen',
            'attempts': 5,
            'size_bytes': 52050,
            'status': 'queued',
            'channel': 'email'},
           {'message_id': 'MSG-0566',
            'recipient': 'dara',
            'attempts': 1,
            'size_bytes': 38350,
            'status': 'sent',
            'channel': 'push'},
           {'message_id': 'MSG-1668',
            'recipient': 'chen',
            'attempts': 4,
            'size_bytes': 57225,
            'status': 'muted',
            'channel': 'push'},
           {'message_id': 'MSG-2020',
            'recipient': 'eli',
            'attempts': 7,
            'size_bytes': 24250,
            'status': 'queued',
            'channel': 'email'},
           {'message_id': 'MSG-2499',
            'recipient': 'ana',
            'attempts': 9,
            'size_bytes': 37600,
            'status': 'muted',
            'channel': 'push'},
           {'message_id': 'MSG-0544',
            'recipient': 'ana',
            'attempts': 3,
            'size_bytes': 24599,
            'status': 'muted',
            'channel': 'email'},
           {'message_id': 'MSG-0847',
            'recipient': 'ben',
            'attempts': 5,
            'size_bytes': 40900,
            'status': 'sent',
            'channel': 'email'},
           {'message_id': 'MSG-6341',
            'recipient': 'ben',
            'attempts': 4,
            'size_bytes': 1925,
            'status': 'failed',
            'channel': 'sms'}]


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
