"""Reads and writes the accounts tables."""
from contextlib import closing

from .models import Account, Member


class AccountStore:
    table = "accounts"
    columns = ('account_id', 'email', 'plan', 'seats', 'country', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, account_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT account_id, email, plan, seats, country, status, updated_at FROM accounts WHERE account_id = %s", (account_id,))
            row = cur.fetchone()
        return Account(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=50):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT account_id, email, plan, seats, country, status, updated_at FROM accounts WHERE status = %s ORDER BY account_id LIMIT %s",
                        (status, limit))
            return [Account(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, account):
        values = tuple(getattr(account, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO accounts (account_id, email, plan, seats, country, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (account_id) DO UPDATE SET email = EXCLUDED.email, plan = EXCLUDED.plan, seats = EXCLUDED.seats, country = EXCLUDED.country, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return account

    def delete(self, account_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM accounts WHERE account_id = %s", (account_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM accounts GROUP BY status")
            return dict(cur.fetchall())


class MemberStore:
    table = "members"
    columns = ('member_id', 'account_id', 'email', 'role', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, member_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT member_id, account_id, email, role, status, updated_at FROM members WHERE member_id = %s", (member_id,))
            row = cur.fetchone()
        return Member(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=100):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT member_id, account_id, email, role, status, updated_at FROM members WHERE status = %s ORDER BY member_id LIMIT %s",
                        (status, limit))
            return [Member(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, member):
        values = tuple(getattr(member, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO members (member_id, account_id, email, role, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (member_id) DO UPDATE SET account_id = EXCLUDED.account_id, email = EXCLUDED.email, role = EXCLUDED.role, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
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
