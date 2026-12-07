"""Tests for notify.bounces."""
import unittest

from notify import bounces

RECORDS = [{'message_id': 'MSG-0148',
            'recipient': 'ben',
            'attempts': 3,
            'size_bytes': 28700,
            'status': 'sent',
            'channel': 'push'},
           {'message_id': 'MSG-8736',
            'recipient': 'dara',
            'attempts': 8,
            'size_bytes': 36325,
            'status': 'muted',
            'channel': 'email'},
           {'message_id': 'MSG-2989',
            'recipient': 'ana',
            'attempts': 4,
            'size_bytes': 44799,
            'status': 'queued',
            'channel': 'push'},
           {'message_id': 'MSG-1525',
            'recipient': 'ana',
            'attempts': 4,
            'size_bytes': 6899,
            'status': 'failed',
            'channel': 'sms'},
           {'message_id': 'MSG-7204',
            'recipient': 'ben',
            'attempts': 8,
            'size_bytes': 10999,
            'status': 'sent',
            'channel': 'email'},
           {'message_id': 'MSG-9961',
            'recipient': 'chen',
            'attempts': 6,
            'size_bytes': 55850,
            'status': 'sent',
            'channel': 'email'},
           {'message_id': 'MSG-0977',
            'recipient': 'eli',
            'attempts': 4,
            'size_bytes': 23299,
            'status': 'queued',
            'channel': 'sms'},
           {'message_id': 'MSG-0854',
            'recipient': 'dara',
            'attempts': 8,
            'size_bytes': 23325,
            'status': 'queued',
            'channel': 'email'},
           {'message_id': 'MSG-3825',
            'recipient': 'dara',
            'attempts': 8,
            'size_bytes': 3025,
            'status': 'failed',
            'channel': 'sms'},
           {'message_id': 'MSG-9738',
            'recipient': 'eli',
            'attempts': 7,
            'size_bytes': 29250,
            'status': 'sent',
            'channel': 'sms'}]


class BouncesTest(unittest.TestCase):
    def test_count_by_status_1(self):
        self.assertEqual(
            bounces.count_by_status(RECORDS[3:8]),
            {'failed': 1, 'muted': 0, 'queued': 2, 'sent': 2},
        )

    def test_count_by_status_2(self):
        self.assertEqual(
            bounces.count_by_status(RECORDS[1:10]),
            {'failed': 2, 'muted': 1, 'queued': 3, 'sent': 3},
        )

    def test_keep_allowed_channel_1(self):
        self.assertEqual(
            bounces.keep_allowed_channel(RECORDS[1:6], ['sms', 'email']),
            [{'attempts': 8,
              'channel': 'email',
              'message_id': 'MSG-8736',
              'recipient': 'dara',
              'size_bytes': 36325,
              'status': 'muted'},
             {'attempts': 4,
              'channel': 'sms',
              'message_id': 'MSG-1525',
              'recipient': 'ana',
              'size_bytes': 6899,
              'status': 'failed'},
             {'attempts': 8,
              'channel': 'email',
              'message_id': 'MSG-7204',
              'recipient': 'ben',
              'size_bytes': 10999,
              'status': 'sent'},
             {'attempts': 6,
              'channel': 'email',
              'message_id': 'MSG-9961',
              'recipient': 'chen',
              'size_bytes': 55850,
              'status': 'sent'}],
        )

    def test_keep_allowed_channel_2(self):
        self.assertEqual(
            bounces.keep_allowed_channel(RECORDS[2:8], ['sms', 'email']),
            [{'attempts': 4,
              'channel': 'sms',
              'message_id': 'MSG-1525',
              'recipient': 'ana',
              'size_bytes': 6899,
              'status': 'failed'},
             {'attempts': 8,
              'channel': 'email',
              'message_id': 'MSG-7204',
              'recipient': 'ben',
              'size_bytes': 10999,
              'status': 'sent'},
             {'attempts': 6,
              'channel': 'email',
              'message_id': 'MSG-9961',
              'recipient': 'chen',
              'size_bytes': 55850,
              'status': 'sent'},
             {'attempts': 4,
              'channel': 'sms',
              'message_id': 'MSG-0977',
              'recipient': 'eli',
              'size_bytes': 23299,
              'status': 'queued'},
             {'attempts': 8,
              'channel': 'email',
              'message_id': 'MSG-0854',
              'recipient': 'dara',
              'size_bytes': 23325,
              'status': 'queued'}],
        )

    def test_channel_shares_1(self):
        self.assertEqual(
            bounces.channel_shares(RECORDS[3:10]),
            {'email': 59, 'sms': 40},
        )

    def test_review_status_1(self):
        self.assertEqual(
            bounces.review_status(RECORDS[1:6]),
            3,
        )

    def test_review_status_2(self):
        self.assertEqual(
            bounces.review_status(RECORDS[1:9]),
            6,
        )

    def test_message_problems_1(self):
        self.assertEqual(
            bounces.message_problems({'message_id': 'MSG-1525', 'recipient': 'ana', 'attempts': -1, 'size_bytes': 6899, 'status': 'unknown', 'channel': 'sms'}),
            ['negative attempts', 'unknown status'],
        )


if __name__ == "__main__":
    unittest.main()
