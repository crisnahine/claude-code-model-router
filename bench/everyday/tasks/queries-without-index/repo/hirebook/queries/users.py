"""The people who sign in, and their sessions."""
from hirebook.db import execute, fetch_all, fetch_one

GET = """
SELECT id, email, name, role, depot_id, last_login_at, disabled_at
FROM users
WHERE id = %(id)s
"""


def get(conn, user_id):
    return fetch_one(conn, GET, {"id": user_id})


TO_SIGN_IN = """
SELECT id, name, role, depot_id
FROM users
WHERE lower(email) = lower(%(email)s)
  AND disabled_at IS NULL
"""


def to_sign_in(conn, email):
    return fetch_one(conn, TO_SIGN_IN, {"email": email.strip()})


BY_EMAIL = """
SELECT id, name, role, disabled_at
FROM users
WHERE email = %(email)s
"""


def by_email(conn, email):
    """For the import of the payroll office's staff list. It gives the address as we have it."""
    return fetch_one(conn, BY_EMAIL, {"email": email})


MECHANICS_OF_DEPOT = """
SELECT DISTINCT u.id, u.name
FROM users u
JOIN workshop_jobs j ON j.mechanic_id = u.id
WHERE u.depot_id = %(depot_id)s
  AND u.disabled_at IS NULL
ORDER BY u.name
"""


def mechanics_of_depot(conn, depot_id):
    return fetch_all(conn, MECHANICS_OF_DEPOT, {"depot_id": depot_id})


SAW_SIGN_IN = """
UPDATE users
SET last_login_at = now()
WHERE id = %(id)s
"""


def saw_sign_in(conn, user_id):
    return execute(conn, SAW_SIGN_IN, {"id": user_id})


SESSION = """
SELECT s.user_id, u.name, u.role, u.depot_id
FROM sessions s
JOIN users u ON u.id = s.user_id
WHERE s.token = %(token)s
  AND s.expires_at > now()
"""


def session(conn, token):
    return fetch_one(conn, SESSION, {"token": token})


START_SESSION = """
INSERT INTO sessions (token, user_id, expires_at)
VALUES (%(token)s, %(user_id)s, now() + interval '12 hours')
"""


def start_session(conn, token, user_id):
    return execute(conn, START_SESSION, {"token": token, "user_id": user_id})


SIGN_OUT_EVERYWHERE = """
DELETE FROM sessions
WHERE user_id = %(user_id)s
"""


def sign_out_everywhere(conn, user_id):
    """After a change of password, or when somebody leaves."""
    return execute(conn, SIGN_OUT_EVERYWHERE, {"user_id": user_id})


OPEN_SESSIONS = """
SELECT token, created_at, expires_at
FROM sessions
WHERE user_id = %(user_id)s
  AND expires_at > now()
ORDER BY created_at
"""


def open_sessions(conn, user_id):
    return fetch_all(conn, OPEN_SESSIONS, {"user_id": user_id})


DELETE_EXPIRED = """
DELETE FROM sessions
WHERE expires_at < now()
"""


def delete_expired(conn):
    return execute(conn, DELETE_EXPIRED)
