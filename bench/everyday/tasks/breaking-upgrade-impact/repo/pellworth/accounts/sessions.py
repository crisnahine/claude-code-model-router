"""Who is signed in. A session is a token in a cookie and an entry in the cache."""
import secrets
import time
from typing import Any, Dict, List, Optional

from pellworth.infra import db
from pellworth.infra.caches import SESSIONS
from pellworth.infra.settings import CONSENT_TTL, NEVER_ENDS, SESSION_TTL, TRUSTED_DEVICE_TTL


def start(customer_id: int, roles: List[str], device: str = "") -> str:
    token = secrets.token_urlsafe(24)
    session = {"customer": customer_id, "roles": sorted(roles), "since": int(time.time()), "device": device}
    SESSIONS.set(token, session, ttl=SESSION_TTL)
    db.execute("INSERT INTO sessions (token, customer_id, device) VALUES (%s, %s, %s)", token, customer_id, device)
    return token


def of(token: str) -> Optional[Dict[str, Any]]:
    """The session of a token, whose two weeks start again."""
    session = SESSIONS.get(token)
    if session is not None:
        SESSIONS.touch(token, SESSION_TTL)
    return session


def end(token: str) -> None:
    SESSIONS.delete(token)
    db.execute("DELETE FROM sessions WHERE token = %s", token)


def end_others(customer_id: int, keep: str) -> int:
    """After a new password: sign out everywhere else."""
    rows = db.query("SELECT token FROM sessions WHERE customer_id = %s", customer_id)
    others = [row["token"] for row in rows if row["token"] != keep]
    gone = SESSIONS.delete(*others)
    db.execute("DELETE FROM sessions WHERE customer_id = %s AND token <> %s", customer_id, keep)
    return gone


def trust(device: str) -> None:
    """Don't ask this device for a code again. The year starts anew each time it signs in."""
    SESSIONS.set(f"device:{device}", int(time.time()))
    SESSIONS.touch(f"device:{device}", TRUSTED_DEVICE_TTL)


def is_trusted(device: str) -> bool:
    return bool(device) and SESSIONS.exists(f"device:{device}")


def consent(visitor: str, choices: Dict[str, bool]) -> None:
    """The answer to the cookie question, which we may keep for a quarter."""
    SESSIONS.set(f"consent:{visitor}", choices, ttl=CONSENT_TTL)


def accept_terms(customer_id: int, version: str) -> None:
    """The version of our terms that somebody agreed to is kept for as long as they have an account."""
    db.execute("INSERT INTO accepted_terms (customer_id, version) VALUES (%s, %s)", customer_id, version)
    SESSIONS.set(f"terms:{customer_id}", version, NEVER_ENDS)
