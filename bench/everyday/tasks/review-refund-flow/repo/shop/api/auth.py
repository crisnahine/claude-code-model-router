"""Who sends a request: a token in the Authorization header, of which we keep the digest."""
import datetime as dt
import hashlib
import secrets

from shop import clock
from shop.people import Caller


def _digest(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def issue(conn, caller, hours=12):
    """Makes a token for a caller and returns it. This is the only time that anybody sees it."""
    token = secrets.token_urlsafe(32)
    expires_at = clock.to_text(clock.now() + dt.timedelta(hours=hours))
    conn.execute(
        "INSERT INTO api_tokens (digest, caller_id, role, expires_at) VALUES (?, ?, ?, ?)",
        (_digest(token), caller.id, caller.role, expires_at),
    )
    return token


def caller_of(conn, header):
    """The caller that a header stands for, or None."""
    scheme, _, token = (header or "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        return None
    row = conn.execute(
        "SELECT caller_id, role FROM api_tokens WHERE digest = ? AND expires_at > ?",
        (_digest(token.strip()), clock.to_text(clock.now())),
    ).fetchone()
    return Caller(row["caller_id"], row["role"]) if row else None
