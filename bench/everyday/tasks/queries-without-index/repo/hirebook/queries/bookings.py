"""Bookings. What is on a booking is in booking_lines.py."""
from hirebook.db import ends_with, execute, fetch_all, fetch_one

_ROW = "id, reference, customer_id, site_id, depot_id, status, starts_on, ends_on, customer_order_no"
_LIVE = "status IN ('new', 'confirmed', 'out')"

GET = f"""
SELECT {_ROW}, source, created_by, created_at, cancelled_at
FROM bookings
WHERE id = %(id)s
"""


def get(conn, booking_id):
    return fetch_one(conn, GET, {"id": booking_id})


BY_REFERENCE = f"""
SELECT {_ROW}
FROM bookings
WHERE reference = %(reference)s
"""


def by_reference(conn, reference):
    return fetch_one(conn, BY_REFERENCE, {"reference": reference.strip().upper()})


BY_LAST_DIGITS = f"""
SELECT {_ROW}
FROM bookings
WHERE reference LIKE %(pattern)s
ORDER BY starts_on DESC
LIMIT 10
"""


def by_last_digits(conn, digits):
    """Customers tend to read out the last four digits only."""
    return fetch_all(conn, BY_LAST_DIGITS, {"pattern": ends_with(digits)})


BY_ORDER_NO = f"""
SELECT {_ROW}
FROM bookings
WHERE customer_order_no = %(order_no)s
ORDER BY starts_on
"""


def by_order_no(conn, order_no):
    return fetch_all(conn, BY_ORDER_NO, {"order_no": order_no})


LOOK_UP = f"""
SELECT {_ROW}
FROM bookings
WHERE (reference = %(text)s OR customer_order_no = %(text)s)
  AND {_LIVE}
"""


def look_up(conn, text):
    """Our number or theirs: the desk can't always tell which one it was given."""
    return fetch_all(conn, LOOK_UP, {"text": text.strip()})


FOR_CUSTOMER = f"""
SELECT {_ROW}
FROM bookings
WHERE customer_id = %(customer_id)s
ORDER BY starts_on DESC
"""


def for_customer(conn, customer_id):
    return fetch_all(conn, FOR_CUSTOMER, {"customer_id": customer_id})


FOR_CUSTOMER_OR_SITE = f"""
SELECT {_ROW}
FROM bookings
WHERE (customer_id = %(customer_id)s OR site_id = %(site_id)s)
  AND {_LIVE}
"""


def for_customer_or_site(conn, customer_id, site_id):
    """Everything that touches a site: a main contractor's site can have hires of its subcontractors."""
    return fetch_all(conn, FOR_CUSTOMER_OR_SITE, {"customer_id": customer_id, "site_id": site_id})


CALENDAR = f"""
SELECT {_ROW}
FROM bookings
WHERE depot_id = %(depot_id)s
  AND starts_on <= %(last)s
  AND ends_on >= %(first)s
  AND status <> 'cancelled'
ORDER BY starts_on, reference
"""


def calendar(conn, depot_id, first, last):
    return fetch_all(conn, CALENDAR, {"depot_id": depot_id, "first": first, "last": last})


STARTING_ON = f"""
SELECT {_ROW}
FROM bookings
WHERE starts_on = %(day)s
  AND {_LIVE}
ORDER BY depot_id, reference
"""


def starting_on(conn, day):
    """Every hire that starts on a day. The reminder texts go out from this."""
    return fetch_all(conn, STARTING_ON, {"day": day})


WITH_STATUS = f"""
SELECT {_ROW}
FROM bookings
WHERE status = %(status)s
ORDER BY starts_on
LIMIT 500
"""


def with_status(conn, status):
    return fetch_all(conn, WITH_STATUS, {"status": status})


NEW_FROM_WEBSITE = f"""
SELECT {_ROW}
FROM bookings
WHERE reference LIKE 'WEB-%%'
  AND status = 'new'
ORDER BY created_at
"""


def new_from_website(conn):
    """Bookings from the site that nobody has confirmed yet."""
    return fetch_all(conn, NEW_FROM_WEBSITE)


LATEST = f"""
SELECT {_ROW}, created_at
FROM bookings
WHERE status <> 'cancelled'
ORDER BY created_at DESC
LIMIT %(count)s
"""


def latest(conn, count=25):
    return fetch_all(conn, LATEST, {"count": count})


MADE_ON = """
SELECT source, count(*) AS bookings
FROM bookings
WHERE created_at::date = %(day)s
GROUP BY source
"""


def made_on(conn, day):
    """How many bookings came in on a day, per channel."""
    return fetch_all(conn, MADE_ON, {"day": day})


MADE_BY = """
SELECT b.id, b.reference, u.name AS made_by
FROM bookings b
JOIN users u ON u.id = b.created_by
WHERE b.created_at >= %(since)s
ORDER BY u.name, b.created_at
"""


def made_by(conn, since):
    return fetch_all(conn, MADE_BY, {"since": since})


END_BEFORE_START = """
SELECT id, reference, starts_on, ends_on
FROM bookings
WHERE ends_on < starts_on
"""


def end_before_start(conn):
    """There should be none. The old import let a few through."""
    return fetch_all(conn, END_BEFORE_START)


ADD = """
INSERT INTO bookings (reference, customer_id, site_id, depot_id, status, starts_on, ends_on, customer_order_no,
                      source, created_by)
VALUES (%(reference)s, %(customer_id)s, %(site_id)s, %(depot_id)s, 'new', %(starts_on)s, %(ends_on)s,
        %(customer_order_no)s, %(source)s, %(created_by)s)
RETURNING id
"""


def add(conn, **fields):
    return fetch_one(conn, ADD, fields)["id"]


SET_STATUS = """
UPDATE bookings
SET status = %(status)s,
    cancelled_at = CASE WHEN %(status)s = 'cancelled' THEN now() ELSE cancelled_at END
WHERE id = %(id)s
"""


def set_status(conn, booking_id, status):
    return execute(conn, SET_STATUS, {"id": booking_id, "status": status})
