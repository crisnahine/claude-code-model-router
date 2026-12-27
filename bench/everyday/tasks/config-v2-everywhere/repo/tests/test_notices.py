import datetime as dt
import unittest

from jobs import notices

SECRETS = {"MAIL_PASSWORD": "post", "SMS_TOKEN": "try", "SMS_TOKEN_LIVE": "live"}
VALUES = {"ref": "TP81", "day": "Tuesday"}
NOON = dt.datetime(2026, 11, 3, 12, 0)


class NoticesTest(unittest.TestCase):
    def setUp(self):
        self.notices = notices.load("development", environ=SECRETS)

    def test_a_mail(self):
        message = self.notices.message("Late", "jo@example.org", VALUES, NOON)
        self.assertEqual(message["channel"], "mail")
        self.assertEqual(message["subject"], "Your parcel TP81 is running late")
        self.assertEqual(message["port"], 587)
        self.assertEqual(message["password"], "post")
        self.assertEqual(message["at"], NOON)

    def test_a_text(self):
        message = self.notices.message("Late", "+447700900123", VALUES, NOON)
        self.assertEqual((message["channel"], message["sender"], message["token"]), ("sms", "TARNSIDE", "try"))

    def test_staging_sends_no_texts(self):
        staging = notices.load("staging", environ=SECRETS)
        self.assertIsNone(staging.message("Late", "+447700900123", VALUES, NOON))

    def test_nobody_is_woken_up(self):
        self.assertEqual(self.notices.send_at(dt.datetime(2026, 11, 3, 23, 0)), dt.datetime(2026, 11, 4, 7, 15))

    def test_there_is_a_pause_before_each_new_attempt(self):
        self.assertEqual(len(self.notices.delays()), 3)


if __name__ == "__main__":
    unittest.main()
