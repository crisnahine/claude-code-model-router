"""Tests for notify.digests."""
import unittest

from notify import digests

RECORDS = [{'message_id': 'MSG-9935',
            'recipient': 'chen',
            'attempts': 1,
            'size_bytes': 37899,
            'status': 'muted',
            'channel': 'email'},
           {'message_id': 'MSG-2391',
            'recipient': 'ana',
            'attempts': 5,
            'size_bytes': 7200,
            'status': 'failed',
            'channel': 'email'},
           {'message_id': 'MSG-4482',
            'recipient': 'ana',
            'attempts': 2,
            'size_bytes': 31599,
            'status': 'queued',
            'channel': 'email'},
           {'message_id': 'MSG-1545',
            'recipient': 'dara',
            'attempts': 4,
            'size_bytes': 32100,
            'status': 'sent',
            'channel': 'sms'},
           {'message_id': 'MSG-6561',
            'recipient': 'chen',
            'attempts': 1,
            'size_bytes': 14125,
            'status': 'muted',
            'channel': 'email'},
           {'message_id': 'MSG-3107',
            'recipient': 'ana',
            'attempts': 8,
            'size_bytes': 20899,
            'status': 'sent',
            'channel': 'email'},
           {'message_id': 'MSG-6389',
            'recipient': 'ben',
            'attempts': 5,
            'size_bytes': 17450,
            'status': 'queued',
            'channel': 'sms'},
           {'message_id': 'MSG-7035',
            'recipient': 'chen',
            'attempts': 8,
            'size_bytes': 23900,
            'status': 'sent',
            'channel': 'email'},
           {'message_id': 'MSG-7277',
            'recipient': 'ana',
            'attempts': 4,
            'size_bytes': 51000,
            'status': 'failed',
            'channel': 'sms'},
           {'message_id': 'MSG-1832',
            'recipient': 'eli',
            'attempts': 8,
            'size_bytes': 49799,
            'status': 'sent',
            'channel': 'email'}]


class DigestsTest(unittest.TestCase):
    def test_find_message_1(self):
        self.assertEqual(
            digests.find_message(RECORDS[0:6], 'MSG-1545'),
            {'attempts': 4,
             'channel': 'sms',
             'message_id': 'MSG-1545',
             'recipient': 'dara',
             'size_bytes': 32100,
             'status': 'sent'},
        )

    def test_find_message_2(self):
        self.assertEqual(
            digests.find_message(RECORDS[0:10], 'MSG-0000'),
            None,
        )

    def test_by_size_bytes_1(self):
        self.assertEqual(
            digests.by_size_bytes(RECORDS[1:6]),
            [{'attempts': 4,
              'channel': 'sms',
              'message_id': 'MSG-1545',
              'recipient': 'dara',
              'size_bytes': 32100,
              'status': 'sent'},
             {'attempts': 2,
              'channel': 'email',
              'message_id': 'MSG-4482',
              'recipient': 'ana',
              'size_bytes': 31599,
              'status': 'queued'},
             {'attempts': 8,
              'channel': 'email',
              'message_id': 'MSG-3107',
              'recipient': 'ana',
              'size_bytes': 20899,
              'status': 'sent'},
             {'attempts': 1,
              'channel': 'email',
              'message_id': 'MSG-6561',
              'recipient': 'chen',
              'size_bytes': 14125,
              'status': 'muted'},
             {'attempts': 5,
              'channel': 'email',
              'message_id': 'MSG-2391',
              'recipient': 'ana',
              'size_bytes': 7200,
              'status': 'failed'}],
        )

    def test_message_ids_by_recipient_1(self):
        self.assertEqual(
            digests.message_ids_by_recipient(RECORDS[3:8]),
            {'ana': ['MSG-3107'],
             'ben': ['MSG-6389'],
             'chen': ['MSG-6561', 'MSG-7035'],
             'dara': ['MSG-1545']},
        )

    def test_count_in_status_1(self):
        self.assertEqual(
            digests.count_in_status(RECORDS[1:8], 'sent'),
            3,
        )

    def test_total_by_channel_1(self):
        self.assertEqual(
            digests.total_by_channel(RECORDS[3:9]),
            {'email': 58924, 'sms': 100550},
        )

    def test_total_by_channel_2(self):
        self.assertEqual(
            digests.total_by_channel(RECORDS[3:10]),
            {'email': 108723, 'sms': 100550},
        )

    def test_drop_failed_1(self):
        self.assertEqual(
            digests.drop_failed(RECORDS[2:7]),
            [{'attempts': 2,
              'channel': 'email',
              'message_id': 'MSG-4482',
              'recipient': 'ana',
              'size_bytes': 31599,
              'status': 'queued'},
             {'attempts': 4,
              'channel': 'sms',
              'message_id': 'MSG-1545',
              'recipient': 'dara',
              'size_bytes': 32100,
              'status': 'sent'},
             {'attempts': 1,
              'channel': 'email',
              'message_id': 'MSG-6561',
              'recipient': 'chen',
              'size_bytes': 14125,
              'status': 'muted'},
             {'attempts': 8,
              'channel': 'email',
              'message_id': 'MSG-3107',
              'recipient': 'ana',
              'size_bytes': 20899,
              'status': 'sent'},
             {'attempts': 5,
              'channel': 'sms',
              'message_id': 'MSG-6389',
              'recipient': 'ben',
              'size_bytes': 17450,
              'status': 'queued'}],
        )

    def test_drop_failed_2(self):
        self.assertEqual(
            digests.drop_failed(RECORDS[2:8]),
            [{'attempts': 2,
              'channel': 'email',
              'message_id': 'MSG-4482',
              'recipient': 'ana',
              'size_bytes': 31599,
              'status': 'queued'},
             {'attempts': 4,
              'channel': 'sms',
              'message_id': 'MSG-1545',
              'recipient': 'dara',
              'size_bytes': 32100,
              'status': 'sent'},
             {'attempts': 1,
              'channel': 'email',
              'message_id': 'MSG-6561',
              'recipient': 'chen',
              'size_bytes': 14125,
              'status': 'muted'},
             {'attempts': 8,
              'channel': 'email',
              'message_id': 'MSG-3107',
              'recipient': 'ana',
              'size_bytes': 20899,
              'status': 'sent'},
             {'attempts': 5,
              'channel': 'sms',
              'message_id': 'MSG-6389',
              'recipient': 'ben',
              'size_bytes': 17450,
              'status': 'queued'},
             {'attempts': 8,
              'channel': 'email',
              'message_id': 'MSG-7035',
              'recipient': 'chen',
              'size_bytes': 23900,
              'status': 'sent'}],
        )


if __name__ == "__main__":
    unittest.main()
