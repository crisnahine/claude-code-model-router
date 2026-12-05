"""Tests for the records."""
import unittest

from identity.models import Login, Token


class LoginTest(unittest.TestCase):
    def test_round_trip(self):
        login = Login.from_dict({"login_id": "log_1", "unknown": 1})
        self.assertEqual(Login.from_dict(login.to_dict()), login)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Login("log_1").is_final())


class TokenTest(unittest.TestCase):
    def test_round_trip(self):
        token = Token.from_dict({"token_id": "tok_1", "unknown": 1})
        self.assertEqual(Token.from_dict(token.to_dict()), token)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Token("tok_1").is_final())


if __name__ == "__main__":
    unittest.main()
