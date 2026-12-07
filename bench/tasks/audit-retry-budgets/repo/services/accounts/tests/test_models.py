"""Tests for the records."""
import unittest

from accounts.models import Account, Member


class AccountTest(unittest.TestCase):
    def test_round_trip(self):
        account = Account.from_dict({"account_id": "acc_1", "unknown": 1})
        self.assertEqual(Account.from_dict(account.to_dict()), account)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Account("acc_1").is_final())


class MemberTest(unittest.TestCase):
    def test_round_trip(self):
        member = Member.from_dict({"member_id": "mem_1", "unknown": 1})
        self.assertEqual(Member.from_dict(member.to_dict()), member)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Member("mem_1").is_final())


if __name__ == "__main__":
    unittest.main()
