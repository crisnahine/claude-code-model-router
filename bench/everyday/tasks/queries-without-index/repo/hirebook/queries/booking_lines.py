"""The machines on a booking."""
from hirebook.db import execute, fetch_all, fetch_one

FOR_BOOKING = """
SELECT l.line_no, l.model_id, m.name AS model, l.asset_id, l.daily_rate_cents, l.returned_at
FROM booking_lines l
JOIN asset_models m ON m.id = l.model_id
WHERE l.booking_id = %(booking_id)s
ORDER BY l.line_no
"""


def for_booking(conn, booking_id):
    return fetch_all(conn, FOR_BOOKING, {"booking_id": booking_id})


WHO_HAS = """
SELECT booking_id, line_no
FROM booking_lines
WHERE asset_id = %(asset_id)s
  AND returned_at IS NULL
"""


def who_has(conn, asset_id):
    """The booking that has this machine now."""
    return fetch_one(conn, WHO_HAS, {"asset_id": asset_id})


LAST_HIRE = """
SELECT booking_id, line_no, returned_at
FROM booking_lines
WHERE asset_id = %(asset_id)s
ORDER BY booking_id DESC
LIMIT 1
"""


def last_hire(conn, asset_id):
    """The newest booking that a machine was on, returned or not."""
    return fetch_one(conn, LAST_HIRE, {"asset_id": asset_id})


HISTORY_OF_ASSET = """
SELECT booking_id, line_no, daily_rate_cents, returned_at
FROM booking_lines
WHERE asset_id = %(asset_id)s
ORDER BY booking_id DESC
"""


def history_of_asset(conn, asset_id):
    return fetch_all(conn, HISTORY_OF_ASSET, {"asset_id": asset_id})


MODELS_STILL_OUT = """
SELECT model_id, count(*) AS machines
FROM booking_lines
WHERE returned_at IS NULL
  AND asset_id IS NOT NULL
GROUP BY model_id
"""


def models_still_out(conn):
    """How many of each model are with customers. Purchasing reads it before the spring order."""
    return fetch_all(conn, MODELS_STILL_OUT)


FORGOTTEN = """
SELECT l.booking_id, l.line_no, l.asset_id, b.reference
FROM booking_lines l
JOIN bookings b ON b.id = l.booking_id
WHERE b.status = 'closed'
  AND l.returned_at IS NULL
"""


def forgotten(conn):
    """Lines that nobody marked as returned, on bookings that are closed."""
    return fetch_all(conn, FORGOTTEN)


ADD = """
INSERT INTO booking_lines (booking_id, line_no, model_id, asset_id, daily_rate_cents)
VALUES (%(booking_id)s, %(line_no)s, %(model_id)s, %(asset_id)s, %(daily_rate_cents)s)
"""


def add(conn, booking_id, line_no, model_id, daily_rate_cents, asset_id=None):
    return execute(conn, ADD, {"booking_id": booking_id, "line_no": line_no, "model_id": model_id,
                               "asset_id": asset_id, "daily_rate_cents": daily_rate_cents})


MARK_RETURNED = """
UPDATE booking_lines
SET returned_at = %(at)s
WHERE booking_id = %(booking_id)s
  AND line_no = ANY(%(line_nos)s)
  AND returned_at IS NULL
"""


def mark_returned(conn, booking_id, line_nos, at):
    return execute(conn, MARK_RETURNED, {"booking_id": booking_id, "line_nos": sorted(line_nos), "at": at})


REPRICE_FUTURE = """
UPDATE booking_lines
SET daily_rate_cents = %(daily_rate_cents)s
WHERE model_id = %(model_id)s
  AND booking_id IN (
      SELECT id
      FROM bookings
      WHERE status = 'new'
        AND starts_on >= %(from_day)s
  )
"""


def reprice_future(conn, model_id, daily_rate_cents, from_day):
    """Give the bookings that nobody has confirmed yet the new rate of a model."""
    return execute(conn, REPRICE_FUTURE, {"model_id": model_id, "daily_rate_cents": daily_rate_cents,
                                          "from_day": from_day})
