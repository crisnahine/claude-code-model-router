"""Who changed what."""
from hirebook.db import execute, fetch_all

ADD = """
INSERT INTO audit_log (user_id, entity, entity_id, action, detail)
VALUES (%(user_id)s, %(entity)s, %(entity_id)s, %(action)s, %(detail)s)
"""


def add(conn, user_id, entity, entity_id, action, detail=None):
    return execute(conn, ADD, {"user_id": user_id, "entity": entity, "entity_id": entity_id, "action": action,
                               "detail": detail})


HISTORY = """
SELECT l.at, u.name AS who, l.action, l.detail
FROM audit_log l
LEFT JOIN users u ON u.id = l.user_id
WHERE l.entity = %(entity)s
  AND l.entity_id = %(entity_id)s
ORDER BY l.at
"""


def history(conn, entity, entity_id):
    """The history tab of a booking, a customer or a machine."""
    return fetch_all(conn, HISTORY, {"entity": entity, "entity_id": entity_id})


OF_USER = """
SELECT at, entity, entity_id, action
FROM audit_log
WHERE user_id = %(user_id)s
  AND at BETWEEN %(start)s AND %(stop)s
ORDER BY at
"""


def of_user(conn, user_id, start, stop):
    return fetch_all(conn, OF_USER, {"user_id": user_id, "start": start, "stop": stop})


NEWEST = """
SELECT id, at, user_id, entity, entity_id, action
FROM audit_log
ORDER BY at DESC
LIMIT 100
"""


def newest(conn):
    """The page that support keeps open during a release."""
    return fetch_all(conn, NEWEST)


AFTER = """
SELECT id, at, user_id, entity, entity_id, action, detail
FROM audit_log
WHERE id > %(last_id)s
ORDER BY id
LIMIT 5000
"""


def after(conn, last_id):
    """The next part for the insurers' archive, which remembers how far it got."""
    return fetch_all(conn, AFTER, {"last_id": last_id})
