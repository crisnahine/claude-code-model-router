"""Sessions that a cookie carries. The database has the SHA-256 of the cookie's value."""
import dataclasses
import datetime as dt
import hashlib

from alderwick import clock, config

COOKIE = "alderwick_session"


@dataclasses.dataclass(frozen=True)
class Session:
    digest: str
    member_id: int
    csrf: str
    signed_in_at: dt.datetime


def _digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def find(conn, value):
    """The session of a cookie, or None when there is none or it has ended."""
    row = conn.execute(
        "SELECT digest, member_id, csrf, signed_in_at FROM cookie_sessions WHERE digest = ? AND signed_in_at > ?",
        (_digest(value), clock.text(clock.in_days(-config.COOKIE_SESSION_DAYS))),
    ).fetchone()
    if row is None:
        return None
    return Session(row["digest"], row["member_id"], row["csrf"], clock.parse(row["signed_in_at"]))


def end(conn, session):
    conn.execute("DELETE FROM cookie_sessions WHERE digest = ?", (session.digest,))


def end_all(conn, member_id):
    """Ends the cookie sessions of a member, on every device."""
    conn.execute("DELETE FROM cookie_sessions WHERE member_id = ?", (member_id,))


def purge(conn):
    """Deletes the sessions that are over. Returns how many."""
    before = clock.text(clock.in_days(-config.COOKIE_SESSION_DAYS))
    return conn.execute("DELETE FROM cookie_sessions WHERE signed_in_at <= ?", (before,)).rowcount
