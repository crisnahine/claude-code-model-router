"""Tests for notify.preferences."""
import unittest

from notify import preferences

RECORDS = [{'message_id': 'MSG-2139',
            'recipient': 'chen',
            'attempts': 8,
            'size_bytes': 18699,
            'status': 'queued',
            'channel': 'push'},
           {'message_id': 'MSG-0182',
            'recipient': 'ana',
            'attempts': 2,
            'size_bytes': 56125,
            'status': 'sent',
            'channel': 'push'},
           {'message_id': 'MSG-4230',
            'recipient': 'ana',
            'attempts': 1,
            'size_bytes': 27900,
            'status': 'failed',
            'channel': 'push'},
           {'message_id': 'MSG-7682',
            'recipient': 'dara',
            'attempts': 8,
            'size_bytes': 53200,
            'status': 'muted',
            'channel': 'email'},
           {'message_id': 'MSG-0373',
            'recipient': 'ben',
            'attempts': 4,
            'size_bytes': 55000,
            'status': 'muted',
            'channel': 'push'},
           {'message_id': 'MSG-1933',
            'recipient': 'ana',
            'attempts': 3,
            'size_bytes': 15850,
            'status': 'muted',
            'channel': 'sms'},
           {'message_id': 'MSG-6522',
            'recipient': 'ben',
            'attempts': 1,
            'size_bytes': 8825,
            'status': 'muted',
            'channel': 'sms'},
           {'message_id': 'MSG-8372',
            'recipient': 'ana',
            'attempts': 1,
            'size_bytes': 36099,
            'status': 'failed',
            'channel': 'sms'},
           {'message_id': 'MSG-8962',
            'recipient': 'eli',
            'attempts': 5,
            'size_bytes': 33350,
            'status': 'sent',
            'channel': 'sms'},
           {'message_id': 'MSG-4364',
            'recipient': 'ana',
            'attempts': 2,
            'size_bytes': 58700,
            'status': 'sent',
            'channel': 'sms'}]


class PreferencesTest(unittest.TestCase):
    def test_message_ids_by_recipient_1(self):
        self.assertEqual(
            preferences.message_ids_by_recipient(RECORDS[1:7]),
            {'ana': ['MSG-0182', 'MSG-4230', 'MSG-1933'],
             'ben': ['MSG-0373', 'MSG-6522'],
             'dara': ['MSG-7682']},
        )

    def test_flag_failed_1(self):
        self.assertEqual(
            preferences.flag_failed(RECORDS[2:8], 'sam', 'duplicate'),
            2,
        )

    def test_flag_failed_2(self):
        self.assertEqual(
            preferences.flag_failed(RECORDS[3:10], 'lee', 'expired'),
            1,
        )

    def test_move_failed_to_muted_1(self):
        self.assertEqual(
            preferences.move_failed_to_muted(RECORDS[2:6], True),
            [],
        )

    def test_move_failed_to_muted_2(self):
        self.assertEqual(
            preferences.move_failed_to_muted(RECORDS[1:5], False),
            [{'attempts': 1,
              'channel': 'push',
              'message_id': 'MSG-4230',
              'recipient': 'ana',
              'size_bytes': 27900,
              'status': 'muted'}],
        )

    def test_message_id_range_1(self):
        self.assertEqual(
            preferences.message_id_range(RECORDS[2:6]),
            {'first': 'MSG-0373', 'last': 'MSG-7682'},
        )

    def test_message_id_range_2(self):
        self.assertEqual(
            preferences.message_id_range([]),
            {},
        )

    def test_apply_updates_1(self):
        self.assertEqual(
            preferences.apply_updates(RECORDS[0:4], [{'message_id': 'MSG-2139', 'size_bytes': 19199}, {'message_id': 'MSG-0000', 'attempts': 1}]),
            [{'attempts': 8,
              'channel': 'push',
              'message_id': 'MSG-2139',
              'recipient': 'chen',
              'size_bytes': 19199,
              'status': 'queued'},
             {'attempts': 2,
              'channel': 'push',
              'message_id': 'MSG-0182',
              'recipient': 'ana',
              'size_bytes': 56125,
              'status': 'sent'},
             {'attempts': 1,
              'channel': 'push',
              'message_id': 'MSG-4230',
              'recipient': 'ana',
              'size_bytes': 27900,
              'status': 'failed'},
             {'attempts': 8,
              'channel': 'email',
              'message_id': 'MSG-7682',
              'recipient': 'dara',
              'size_bytes': 53200,
              'status': 'muted'}],
        )


if __name__ == "__main__":
    unittest.main()
