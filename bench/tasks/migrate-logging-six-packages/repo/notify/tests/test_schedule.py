"""Tests for notify.schedule."""
import unittest

from notify import schedule

RECORDS = [{'message_id': 'MSG-5317',
            'recipient': 'eli',
            'attempts': 8,
            'size_bytes': 46250,
            'status': 'muted',
            'channel': 'email'},
           {'message_id': 'MSG-0831',
            'recipient': 'chen',
            'attempts': 6,
            'size_bytes': 5100,
            'status': 'failed',
            'channel': 'push'},
           {'message_id': 'MSG-8246',
            'recipient': 'chen',
            'attempts': 5,
            'size_bytes': 27299,
            'status': 'queued',
            'channel': 'push'},
           {'message_id': 'MSG-5513',
            'recipient': 'chen',
            'attempts': 8,
            'size_bytes': 59025,
            'status': 'sent',
            'channel': 'sms'},
           {'message_id': 'MSG-2416',
            'recipient': 'ana',
            'attempts': 0,
            'size_bytes': 25825,
            'status': 'failed',
            'channel': 'push'},
           {'message_id': 'MSG-6432',
            'recipient': 'eli',
            'attempts': 3,
            'size_bytes': 14725,
            'status': 'sent',
            'channel': 'push'},
           {'message_id': 'MSG-8954',
            'recipient': 'ben',
            'attempts': 0,
            'size_bytes': 59825,
            'status': 'sent',
            'channel': 'sms'},
           {'message_id': 'MSG-6663',
            'recipient': 'dara',
            'attempts': 1,
            'size_bytes': 34399,
            'status': 'queued',
            'channel': 'push'},
           {'message_id': 'MSG-2695',
            'recipient': 'eli',
            'attempts': 9,
            'size_bytes': 20000,
            'status': 'queued',
            'channel': 'email'},
           {'message_id': 'MSG-9856',
            'recipient': 'chen',
            'attempts': 4,
            'size_bytes': 48025,
            'status': 'sent',
            'channel': 'sms'}]


class ScheduleTest(unittest.TestCase):
    def test_by_size_bytes_1(self):
        self.assertEqual(
            schedule.by_size_bytes(RECORDS[0:10]),
            [{'attempts': 0,
              'channel': 'sms',
              'message_id': 'MSG-8954',
              'recipient': 'ben',
              'size_bytes': 59825,
              'status': 'sent'},
             {'attempts': 8,
              'channel': 'sms',
              'message_id': 'MSG-5513',
              'recipient': 'chen',
              'size_bytes': 59025,
              'status': 'sent'},
             {'attempts': 4,
              'channel': 'sms',
              'message_id': 'MSG-9856',
              'recipient': 'chen',
              'size_bytes': 48025,
              'status': 'sent'},
             {'attempts': 8,
              'channel': 'email',
              'message_id': 'MSG-5317',
              'recipient': 'eli',
              'size_bytes': 46250,
              'status': 'muted'},
             {'attempts': 1,
              'channel': 'push',
              'message_id': 'MSG-6663',
              'recipient': 'dara',
              'size_bytes': 34399,
              'status': 'queued'},
             {'attempts': 5,
              'channel': 'push',
              'message_id': 'MSG-8246',
              'recipient': 'chen',
              'size_bytes': 27299,
              'status': 'queued'},
             {'attempts': 0,
              'channel': 'push',
              'message_id': 'MSG-2416',
              'recipient': 'ana',
              'size_bytes': 25825,
              'status': 'failed'},
             {'attempts': 9,
              'channel': 'email',
              'message_id': 'MSG-2695',
              'recipient': 'eli',
              'size_bytes': 20000,
              'status': 'queued'},
             {'attempts': 3,
              'channel': 'push',
              'message_id': 'MSG-6432',
              'recipient': 'eli',
              'size_bytes': 14725,
              'status': 'sent'},
             {'attempts': 6,
              'channel': 'push',
              'message_id': 'MSG-0831',
              'recipient': 'chen',
              'size_bytes': 5100,
              'status': 'failed'}],
        )

    def test_flag_failed_1(self):
        self.assertEqual(
            schedule.flag_failed(RECORDS[1:10], 'ops', 'duplicate'),
            2,
        )

    def test_flag_failed_2(self):
        self.assertEqual(
            schedule.flag_failed(RECORDS[3:9], 'ops', 'expired'),
            1,
        )

    def test_plan_retries_1(self):
        self.assertEqual(
            schedule.plan_retries(RECORDS[2:10], 4),
            [['MSG-8246', 2],
             ['MSG-5513', 1],
             ['MSG-2416', 1],
             ['MSG-6432', 4],
             ['MSG-8954', 1],
             ['MSG-6663', 2],
             ['MSG-2695', 2],
             ['MSG-9856', 1]],
        )

    def test_plan_retries_2(self):
        self.assertEqual(
            schedule.plan_retries(RECORDS[2:9], 2),
            [['MSG-8246', 2],
             ['MSG-5513', 1],
             ['MSG-2416', 1],
             ['MSG-6432', 2],
             ['MSG-8954', 1],
             ['MSG-6663', 2],
             ['MSG-2695', 2]],
        )

    def test_page_of_messages_1(self):
        self.assertEqual(
            schedule.page_of_messages(RECORDS[3:8], 1, 2),
            {'items': ['MSG-5513', 'MSG-2416'], 'more': True},
        )

    def test_scale_size_bytes_1(self):
        self.assertEqual(
            schedule.scale_size_bytes(RECORDS[2:6], 125),
            [34124, 73781, 32281, 18406],
        )

    def test_scale_size_bytes_2(self):
        self.assertEqual(
            schedule.scale_size_bytes(RECORDS[2:9], 125),
            [34124, 73781, 32281, 18406, 74781, 42999, 25000],
        )

    def test_apply_updates_1(self):
        self.assertEqual(
            schedule.apply_updates(RECORDS[0:7], [{'message_id': 'MSG-8246', 'size_bytes': 27799}, {'message_id': 'MSG-0000', 'attempts': 1}]),
            [{'attempts': 8,
              'channel': 'email',
              'message_id': 'MSG-5317',
              'recipient': 'eli',
              'size_bytes': 46250,
              'status': 'muted'},
             {'attempts': 6,
              'channel': 'push',
              'message_id': 'MSG-0831',
              'recipient': 'chen',
              'size_bytes': 5100,
              'status': 'failed'},
             {'attempts': 5,
              'channel': 'push',
              'message_id': 'MSG-8246',
              'recipient': 'chen',
              'size_bytes': 27799,
              'status': 'queued'},
             {'attempts': 8,
              'channel': 'sms',
              'message_id': 'MSG-5513',
              'recipient': 'chen',
              'size_bytes': 59025,
              'status': 'sent'},
             {'attempts': 0,
              'channel': 'push',
              'message_id': 'MSG-2416',
              'recipient': 'ana',
              'size_bytes': 25825,
              'status': 'failed'},
             {'attempts': 3,
              'channel': 'push',
              'message_id': 'MSG-6432',
              'recipient': 'eli',
              'size_bytes': 14725,
              'status': 'sent'},
             {'attempts': 0,
              'channel': 'sms',
              'message_id': 'MSG-8954',
              'recipient': 'ben',
              'size_bytes': 59825,
              'status': 'sent'}],
        )


if __name__ == "__main__":
    unittest.main()
