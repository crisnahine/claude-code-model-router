"""Reads and writes the loyalty tables."""
from contextlib import closing

from .models import Member, Reward


class MemberStore:
    table = "members"
    columns = ('member_id', 'customer_id', 'tier', 'points', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, member_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT member_id, customer_id, tier, points, status, updated_at FROM members WHERE member_id = %s", (member_id,))
            row = cur.fetchone()
        return Member(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=100):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT member_id, customer_id, tier, points, status, updated_at FROM members WHERE status = %s ORDER BY member_id LIMIT %s",
                        (status, limit))
            return [Member(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, member):
        values = tuple(getattr(member, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO members (member_id, customer_id, tier, points, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (member_id) DO UPDATE SET customer_id = EXCLUDED.customer_id, tier = EXCLUDED.tier, points = EXCLUDED.points, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return member

    def delete(self, member_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM members WHERE member_id = %s", (member_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM members GROUP BY status")
            return dict(cur.fetchall())


class RewardStore:
    table = "rewards"
    columns = ('reward_id', 'member_id', 'points', 'kind', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, reward_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT reward_id, member_id, points, kind, status, updated_at FROM rewards WHERE reward_id = %s", (reward_id,))
            row = cur.fetchone()
        return Reward(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=100):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT reward_id, member_id, points, kind, status, updated_at FROM rewards WHERE status = %s ORDER BY reward_id LIMIT %s",
                        (status, limit))
            return [Reward(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, reward):
        values = tuple(getattr(reward, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO rewards (reward_id, member_id, points, kind, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (reward_id) DO UPDATE SET member_id = EXCLUDED.member_id, points = EXCLUDED.points, kind = EXCLUDED.kind, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return reward

    def delete(self, reward_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM rewards WHERE reward_id = %s", (reward_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM rewards GROUP BY status")
            return dict(cur.fetchall())
