"""Sessions that tokens carry (docs/sessions.md). The database has the SHA-256 of a refresh token."""
import dataclasses
import hashlib
import secrets

from alderwick import clock, config
from alderwick.auth import tokens
from alderwick.db import transaction
from alderwick.errors import Unauthorized


@dataclasses.dataclass(frozen=True)
class Pair:
    access: str
    refresh: str


def _digest(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def start(conn, member_id, signed_in_at=None):
    """Starts a session for a member who signed in now, or at an earlier time. The caller is inside a transaction."""
    signed_in_at = signed_in_at or clock.now()
    session_id = conn.execute(
        "INSERT INTO token_sessions (member_id, signed_in_at, ends_at) VALUES (?, ?, ?)",
        (member_id, clock.text(signed_in_at), clock.text(clock.in_days(config.SESSION_DAYS, signed_in_at))),
    ).lastrowid
    return _next_pair(conn, session_id, member_id)


def _next_pair(conn, session_id, member_id):
    token = secrets.token_urlsafe(32)
    conn.execute(
        "INSERT INTO refresh_tokens (digest, session_id, expires_at) VALUES (?, ?, ?)",
        (_digest(token), session_id, clock.text(clock.in_days(config.REFRESH_DAYS))),
    )
    return Pair(tokens.issue(member_id), token)


def _is_good(row):
    """Whether a refresh token can be traded, for the row that `refresh` reads."""
    return row["ended_at"] is None and row["active"] and row["expires_at"] > clock.text()


def _end(conn, session_id):
    conn.execute("UPDATE token_sessions SET ended_at = ? WHERE id = ? AND ended_at IS NULL", (clock.text(), session_id))


def refresh(conn, token):
    """Trades a refresh token for the next pair. Opens a transaction."""
    with transaction(conn):
        row = conn.execute(
            "SELECT t.session_id, t.expires_at, t.used_at, s.member_id, s.ended_at, m.active FROM refresh_tokens t"
            " JOIN token_sessions s ON s.id = t.session_id JOIN members m ON m.id = s.member_id WHERE t.digest = ?",
            (_digest(token),),
        ).fetchone()
        if row is None:
            raise Unauthorized("no such refresh token")
        if row["used_at"] is not None:
            _end(conn, row["session_id"])
            raise Unauthorized("this refresh token was used before, so its session has ended")
        if not _is_good(row):
            raise Unauthorized("this session has ended")
        conn.execute("UPDATE refresh_tokens SET used_at = ? WHERE digest = ?", (clock.text(), _digest(token)))
        return _next_pair(conn, row["session_id"], row["member_id"])


def end(conn, token):
    """Ends the session of a refresh token. A token that we don't know ends nothing."""
    row = conn.execute("SELECT session_id FROM refresh_tokens WHERE digest = ?", (_digest(token),)).fetchone()
    if row is not None:
        _end(conn, row["session_id"])


def end_all(conn, member_id):
    """Ends the token sessions of a member, on every device."""
    conn.execute(
        "UPDATE token_sessions SET ended_at = ? WHERE member_id = ? AND ended_at IS NULL", (clock.text(), member_id)
    )


def of_member(conn, member_id):
    """(signed in at, ends at) of the member's sessions that haven't ended, the newest first."""
    rows = conn.execute(
        "SELECT signed_in_at, ends_at FROM token_sessions s WHERE member_id = ? AND ended_at IS NULL AND ends_at > ?"
        " AND EXISTS (SELECT 1 FROM refresh_tokens t"
        " WHERE t.session_id = s.id AND t.used_at IS NULL AND t.expires_at > ?)"
        " ORDER BY signed_in_at DESC, id DESC",
        (member_id, clock.text(), clock.text()),
    )
    return [tuple(row) for row in rows]


def purge(conn):
    """Deletes the sessions that ended, or whose last refresh token ran out, over a week ago. Returns how many."""
    before = clock.text(clock.in_days(-config.KEEP_ENDED_DAYS))
    done = conn.execute(
        "DELETE FROM token_sessions WHERE ended_at < ? OR NOT EXISTS"
        " (SELECT 1 FROM refresh_tokens t WHERE t.session_id = token_sessions.id AND t.expires_at >= ?)",
        (before, before),
    )
    return done.rowcount
