"""Tests for the records."""
import unittest

from loyalty.models import Member, Reward


class MemberTest(unittest.TestCase):
    def test_round_trip(self):
        member = Member.from_dict({"member_id": "mem_1", "unknown": 1})
        self.assertEqual(Member.from_dict(member.to_dict()), member)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Member("mem_1").is_final())


class RewardTest(unittest.TestCase):
    def test_round_trip(self):
        reward = Reward.from_dict({"reward_id": "rew_1", "unknown": 1})
        self.assertEqual(Reward.from_dict(reward.to_dict()), reward)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Reward("rew_1").is_final())


if __name__ == "__main__":
    unittest.main()
