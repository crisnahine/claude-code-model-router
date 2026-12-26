"""Safety checks of the machines."""
from hirebook.db import execute, fetch_all, fetch_one

LAST_OF_ASSET = """
SELECT id, done_on, result, certificate_no
FROM inspections
WHERE asset_id = %(asset_id)s
ORDER BY done_on DESC
LIMIT 1
"""


def last_of_asset(conn, asset_id):
    return fetch_one(conn, LAST_OF_ASSET, {"asset_id": asset_id})


BY_INSPECTOR = """
SELECT id, asset_id, done_on, result
FROM inspections
WHERE inspector_id = %(inspector_id)s
  AND done_on >= %(since)s
ORDER BY done_on
"""


def by_inspector(conn, inspector_id, since):
    return fetch_all(conn, BY_INSPECTOR, {"inspector_id": inspector_id, "since": since})


FAILED_SINCE = """
SELECT asset_id, inspector_id, done_on, notes
FROM inspections
WHERE done_on >= %(since)s
  AND result = 'fail'
ORDER BY done_on
"""


def failed_since(conn, since):
    return fetch_all(conn, FAILED_SINCE, {"since": since})


NEVER_DONE = """
SELECT a.id, a.serial_no, a.purchased_on
FROM assets a
WHERE a.retired_on IS NULL
  AND NOT EXISTS (
      SELECT 1
      FROM inspections i
      WHERE i.asset_id = a.id
  )
"""


def never_done(conn):
    """Machines that came in and were never checked."""
    return fetch_all(conn, NEVER_DONE)


ADD = """
INSERT INTO inspections (asset_id, inspector_id, done_on, result, certificate_no, notes)
VALUES (%(asset_id)s, %(inspector_id)s, %(done_on)s, %(result)s, %(certificate_no)s, %(notes)s)
"""


def add(conn, **fields):
    return execute(conn, ADD, fields)


SET_NEXT_DUE = """
UPDATE assets
SET inspection_due_on = %(done_on)s::date + m.inspection_days
FROM asset_models m
WHERE m.id = assets.model_id
  AND assets.id = %(asset_id)s
"""


def set_next_due(conn, asset_id, done_on):
    return execute(conn, SET_NEXT_DUE, {"asset_id": asset_id, "done_on": done_on})
