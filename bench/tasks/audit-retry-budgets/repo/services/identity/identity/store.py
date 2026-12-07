"""Reads and writes the identity tables."""
from contextlib import closing

from .models import Login, Token


class LoginStore:
    table = "logins"
    columns = ('login_id', 'user_id', 'method', 'ip', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, login_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT login_id, user_id, method, ip, status, updated_at FROM logins WHERE login_id = %s", (login_id,))
            row = cur.fetchone()
        return Login(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=500):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT login_id, user_id, method, ip, status, updated_at FROM logins WHERE status = %s ORDER BY login_id LIMIT %s",
                        (status, limit))
            return [Login(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, login):
        values = tuple(getattr(login, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO logins (login_id, user_id, method, ip, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (login_id) DO UPDATE SET user_id = EXCLUDED.user_id, method = EXCLUDED.method, ip = EXCLUDED.ip, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return login

    def delete(self, login_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM logins WHERE login_id = %s", (login_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM logins GROUP BY status")
            return dict(cur.fetchall())


class TokenStore:
    table = "tokens"
    columns = ('token_id', 'user_id', 'scope', 'expires_at', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, token_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT token_id, user_id, scope, expires_at, status, updated_at FROM tokens WHERE token_id = %s", (token_id,))
            row = cur.fetchone()
        return Token(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=100):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT token_id, user_id, scope, expires_at, status, updated_at FROM tokens WHERE status = %s ORDER BY token_id LIMIT %s",
                        (status, limit))
            return [Token(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, token):
        values = tuple(getattr(token, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO tokens (token_id, user_id, scope, expires_at, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (token_id) DO UPDATE SET user_id = EXCLUDED.user_id, scope = EXCLUDED.scope, expires_at = EXCLUDED.expires_at, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return token

    def delete(self, token_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM tokens WHERE token_id = %s", (token_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM tokens GROUP BY status")
            return dict(cur.fetchall())
