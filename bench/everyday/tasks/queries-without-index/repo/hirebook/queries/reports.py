"""What the office reads at the end of a week or a month."""
from hirebook.db import fetch_all, fetch_one

_HIRED = "b.status IN ('out', 'returned', 'closed')"

REVENUE_BY_DEPOT = """
SELECT d.name AS depot, sum(i.total_cents) AS cents
FROM invoices i
JOIN bookings b ON b.id = i.booking_id
JOIN depots d ON d.id = b.depot_id
WHERE i.issued_on >= %(first)s
  AND i.issued_on < %(next_first)s
GROUP BY d.name
ORDER BY cents DESC
"""


def revenue_by_depot(conn, first, next_first):
    return fetch_all(conn, REVENUE_BY_DEPOT, {"first": first, "next_first": next_first})


STATEMENT = """
SELECT issued_on AS day, number AS what, total_cents AS cents
FROM invoices
WHERE customer_id = %(customer_id)s
  AND issued_on >= %(since)s
UNION ALL
SELECT p.received_on, p.method, -p.amount_cents
FROM payments p
JOIN invoices i ON i.id = p.invoice_id
WHERE i.customer_id = %(customer_id)s
  AND p.received_on >= %(since)s
ORDER BY day
"""


def statement(conn, customer_id, since):
    """What a customer was billed and what it paid, in one list."""
    return fetch_all(conn, STATEMENT, {"customer_id": customer_id, "since": since})


BUSIEST_MODELS = f"""
WITH hired AS (
    SELECT l.model_id, b.depot_id, b.ends_on - b.starts_on + 1 AS days
    FROM booking_lines l
    JOIN bookings b ON b.id = l.booking_id
    WHERE {_HIRED}
      AND b.starts_on >= %(since)s
)
SELECT m.name, sum(h.days) AS days
FROM hired h
JOIN asset_models m ON m.id = h.model_id
GROUP BY m.name
ORDER BY days DESC
LIMIT 20
"""


def busiest_models(conn, since):
    return fetch_all(conn, BUSIEST_MODELS, {"since": since})


SAME_TAX_NO = """
SELECT a.id, a.name, b.id AS other_id, b.name AS other_name, a.tax_no
FROM customers a
JOIN customers b ON b.tax_no = a.tax_no AND b.id <> a.id
WHERE a.closed_at IS NULL
  AND b.closed_at IS NULL
ORDER BY a.tax_no
"""


def same_tax_no(conn):
    """Customers that are in there twice."""
    return fetch_all(conn, SAME_TAX_NO)


CHANNELS = """
SELECT source, count(*) AS bookings, count(cancelled_at) AS cancelled
FROM bookings
GROUP BY source
ORDER BY bookings DESC
"""


def channels(conn):
    return fetch_all(conn, CHANNELS)


MAIL_BY_ROLE = """
SELECT c.role, count(*) AS messages
FROM outbox o
JOIN contacts c ON lower(c.email) = lower(o.recipient)
WHERE o.channel = 'mail'
  AND o.sent_at >= %(since)s
GROUP BY c.role
ORDER BY messages DESC
"""


def mail_by_role(conn, since):
    """Who at our customers gets our mail: site managers, or their bookkeepers?"""
    return fetch_all(conn, MAIL_BY_ROLE, {"since": since})


MACHINES_STANDING = """
SELECT a.id, a.serial_no, m.name AS model, d.name AS depot
FROM assets a
JOIN asset_models m ON m.id = a.model_id
JOIN depots d ON d.id = a.depot_id
WHERE a.status = 'in'
  AND NOT EXISTS (
      SELECT 1
      FROM booking_lines l
      WHERE l.asset_id = a.id
        AND l.booking_id > %(booking_id)s
  )
"""


def machines_standing(conn, booking_id):
    """Machines that were on no booking since this one."""
    return fetch_all(conn, MACHINES_STANDING, {"booking_id": booking_id})


MORNING_FIGURES = f"""
SELECT
    (SELECT count(*) FROM bookings b WHERE {_HIRED} AND b.ends_on >= current_date) AS on_hire,
    (SELECT count(*) FROM assets a WHERE a.status = 'workshop') AS in_workshop,
    (SELECT count(*) FROM payments p WHERE p.received_on = current_date - 1) AS paid_yesterday
"""


def morning_figures(conn):
    return fetch_one(conn, MORNING_FIGURES)


EVENING_FIGURES = """
SELECT
    (SELECT count(*) FROM bookings b WHERE b.status = 'new') AS to_confirm,
    (SELECT count(*) FROM faults f WHERE f.closed_at IS NULL) AS faults,
    (SELECT count(*) FROM deliveries e WHERE e.done_at IS NULL AND e.planned_for < current_date) AS missed
"""


def evening_figures(conn):
    return fetch_one(conn, EVENING_FIGURES)
