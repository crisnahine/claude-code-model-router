"""What is wrong with a machine, as drivers, desks and customers reported it."""
from hirebook.db import execute, fetch_all, fetch_one

OPEN_FOR_ASSET = """
SELECT id, reported_at, severity, status, description
FROM faults
WHERE asset_id = %(asset_id)s
  AND closed_at IS NULL
ORDER BY severity DESC
"""


def open_for_asset(conn, asset_id):
    return fetch_all(conn, OPEN_FOR_ASSET, {"asset_id": asset_id})


ALL_FOR_ASSET = """
SELECT id, reported_at, severity, status, description, closed_at
FROM faults
WHERE asset_id = %(asset_id)s
ORDER BY reported_at DESC
"""


def all_for_asset(conn, asset_id):
    """The whole history, for when we decide whether a machine is worth another repair."""
    return fetch_all(conn, ALL_FOR_ASSET, {"asset_id": asset_id})


REPORTED_SINCE = """
SELECT f.id, f.asset_id, f.severity, f.description, u.name AS reported_by
FROM faults f
LEFT JOIN users u ON u.id = f.reported_by
WHERE f.reported_at >= %(since)s
ORDER BY f.reported_at DESC
"""


def reported_since(conn, since):
    return fetch_all(conn, REPORTED_SINCE, {"since": since})


SEVERE = """
SELECT id, asset_id, reported_at, description
FROM faults
WHERE severity >= %(severity)s
  AND closed_at IS NULL
ORDER BY severity DESC, reported_at
"""


def severe(conn, severity=4):
    """Open faults that keep a machine in the yard."""
    return fetch_all(conn, SEVERE, {"severity": severity})


OLDEST_NEW = """
SELECT id, asset_id, reported_at, severity, description
FROM faults
WHERE status = 'new'
ORDER BY reported_at
LIMIT 50
"""


def oldest_new(conn):
    return fetch_all(conn, OLDEST_NEW)


ADD = """
INSERT INTO faults (asset_id, reported_by, severity, status, description)
VALUES (%(asset_id)s, %(reported_by)s, %(severity)s, 'new', %(description)s)
RETURNING id
"""


def add(conn, asset_id, severity, description, reported_by=None):
    return fetch_one(conn, ADD, {"asset_id": asset_id, "severity": severity, "description": description,
                                 "reported_by": reported_by})["id"]


CLOSE = """
UPDATE faults
SET status = %(status)s, closed_at = now()
WHERE id = %(id)s
"""


def close(conn, fault_id, status="fixed"):
    return execute(conn, CLOSE, {"id": fault_id, "status": status})
