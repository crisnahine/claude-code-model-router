"""Invoices and their lines."""
from hirebook.db import execute, fetch_all, fetch_one

_HEAD = "i.id, i.number, i.customer_id, i.booking_id, i.status, i.issued_on, i.due_on, i.total_cents, i.paid_cents"
_TO_PAY = "i.status IN ('issued', 'overdue')"

GET = f"""
SELECT {_HEAD}, i.sent_to
FROM invoices i
WHERE i.id = %(id)s
"""


def get(conn, invoice_id):
    return fetch_one(conn, GET, {"id": invoice_id})


BY_NUMBER = f"""
SELECT {_HEAD}
FROM invoices i
WHERE i.number = %(number)s
"""


def by_number(conn, number):
    return fetch_one(conn, BY_NUMBER, {"number": number.strip()})


FOR_CUSTOMER = f"""
SELECT {_HEAD}
FROM invoices i
WHERE i.customer_id = %(customer_id)s
  AND i.status <> 'draft'
ORDER BY i.issued_on DESC
"""


def for_customer(conn, customer_id):
    return fetch_all(conn, FOR_CUSTOMER, {"customer_id": customer_id})


FOR_BOOKING = f"""
SELECT {_HEAD}
FROM invoices i
WHERE i.booking_id = %(booking_id)s
ORDER BY i.id
"""


def for_booking(conn, booking_id):
    """A long hire has one invoice per month."""
    return fetch_all(conn, FOR_BOOKING, {"booking_id": booking_id})


LATE = f"""
SELECT {_HEAD}, c.name AS customer, c.phone
FROM invoices i
JOIN customers c ON c.id = i.customer_id
WHERE {_TO_PAY}
  AND i.due_on < current_date - %(days)s::integer
ORDER BY i.due_on
"""


def late(conn, days=0):
    return fetch_all(conn, LATE, {"days": days})


BECOMES_OVERDUE = """
UPDATE invoices
SET status = 'overdue'
WHERE status = 'issued'
  AND due_on < current_date
"""


def becomes_overdue(conn):
    return execute(conn, BECOMES_OVERDUE)


NEXT_TO_CHASE = f"""
SELECT {_HEAD}
FROM invoices i
WHERE {_TO_PAY}
ORDER BY i.due_on
LIMIT 25
"""


def next_to_chase(conn):
    return fetch_all(conn, NEXT_TO_CHASE)


DUE_BETWEEN = f"""
SELECT {_HEAD}
FROM invoices i
WHERE i.due_on BETWEEN %(first)s AND %(last)s
ORDER BY i.due_on, i.number
"""


def due_between(conn, first, last):
    """What we expected to come in over a period, paid by now or not."""
    return fetch_all(conn, DUE_BETWEEN, {"first": first, "last": last})


DUE_WITH_STATUS = f"""
SELECT {_HEAD}
FROM invoices i
WHERE i.status = %(status)s
  AND i.due_on <= %(day)s
ORDER BY i.due_on
"""


def due_with_status(conn, status, day):
    return fetch_all(conn, DUE_WITH_STATUS, {"status": status, "day": day})


ISSUED_IN = f"""
SELECT {_HEAD}
FROM invoices i
WHERE i.issued_on >= %(first)s
  AND i.issued_on < %(next_first)s
ORDER BY i.number
"""


def issued_in(conn, first, next_first):
    """The invoices of one month, for the accountants."""
    return fetch_all(conn, ISSUED_IN, {"first": first, "next_first": next_first})


LINES = """
SELECT line_no, description, amount_cents
FROM invoice_lines
WHERE invoice_id = %(invoice_id)s
ORDER BY line_no
"""


def lines(conn, invoice_id):
    return fetch_all(conn, LINES, {"invoice_id": invoice_id})


ADD = """
INSERT INTO invoices (number, customer_id, booking_id, status, issued_on, due_on, total_cents, sent_to)
VALUES (%(number)s, %(customer_id)s, %(booking_id)s, 'issued', %(issued_on)s, %(due_on)s, %(total_cents)s, %(sent_to)s)
RETURNING id
"""


def add(conn, **fields):
    return fetch_one(conn, ADD, fields)["id"]


ADD_LINE = """
INSERT INTO invoice_lines (invoice_id, line_no, description, amount_cents)
VALUES (%(invoice_id)s, %(line_no)s, %(description)s, %(amount_cents)s)
"""


def add_line(conn, invoice_id, line_no, description, amount_cents):
    return execute(conn, ADD_LINE, {"invoice_id": invoice_id, "line_no": line_no, "description": description,
                                    "amount_cents": amount_cents})


ADD_PAID = """
UPDATE invoices
SET paid_cents = paid_cents + %(cents)s,
    status = CASE WHEN paid_cents + %(cents)s >= total_cents THEN 'paid' ELSE status END
WHERE id = %(id)s
"""


def add_paid(conn, invoice_id, cents):
    return execute(conn, ADD_PAID, {"id": invoice_id, "cents": cents})
