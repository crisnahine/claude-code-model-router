"""Tests for the records."""
import unittest

from notifications.models import Message, Preference


class MessageTest(unittest.TestCase):
    def test_round_trip(self):
        message = Message.from_dict({"message_id": "mes_1", "unknown": 1})
        self.assertEqual(Message.from_dict(message.to_dict()), message)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Message("mes_1").is_final())


class PreferenceTest(unittest.TestCase):
    def test_round_trip(self):
        preference = Preference.from_dict({"preference_id": "pre_1", "unknown": 1})
        self.assertEqual(Preference.from_dict(preference.to_dict()), preference)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Preference("pre_1").is_final())


if __name__ == "__main__":
    unittest.main()
