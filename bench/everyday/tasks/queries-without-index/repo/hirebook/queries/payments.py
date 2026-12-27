"""Money that came in."""
from hirebook.db import execute, fetch_all, fetch_one

FOR_INVOICE = """
SELECT id, received_on, amount_cents, method, bank_ref
FROM payments
WHERE invoice_id = %(invoice_id)s
ORDER BY received_on
"""


def for_invoice(conn, invoice_id):
    return fetch_all(conn, FOR_INVOICE, {"invoice_id": invoice_id})


BY_BANK_REF = """
SELECT id, invoice_id, received_on, amount_cents
FROM payments
WHERE bank_ref = %(bank_ref)s
"""


def by_bank_ref(conn, bank_ref):
    """The match asks this first, so that a bank file that is read twice books nothing twice."""
    return fetch_all(conn, BY_BANK_REF, {"bank_ref": bank_ref})


BY_BANK_REF_NO_SPACES = """
SELECT id, invoice_id, received_on, amount_cents
FROM payments
WHERE replace(bank_ref, ' ', '') = %(bank_ref)s
"""


def by_bank_ref_no_spaces(conn, bank_ref):
    """Some banks put a space after every fourth character."""
    return fetch_all(conn, BY_BANK_REF_NO_SPACES, {"bank_ref": bank_ref.replace(" ", "")})


NOT_MATCHED = """
SELECT id, received_on, amount_cents, bank_ref
FROM payments
WHERE invoice_id IS NULL
ORDER BY received_on
"""


def not_matched(conn):
    return fetch_all(conn, NOT_MATCHED)


RECEIVED_IN = """
SELECT method, sum(amount_cents) AS cents
FROM payments
WHERE received_on >= %(first)s
  AND received_on < %(next_first)s
GROUP BY method
"""


def received_in(conn, first, next_first):
    return fetch_all(conn, RECEIVED_IN, {"first": first, "next_first": next_first})


ADD = """
INSERT INTO payments (invoice_id, received_on, amount_cents, method, bank_ref)
VALUES (%(invoice_id)s, %(received_on)s, %(amount_cents)s, %(method)s, %(bank_ref)s)
RETURNING id
"""


def add(conn, **fields):
    return fetch_one(conn, ADD, fields)["id"]


SET_INVOICE = """
UPDATE payments
SET invoice_id = %(invoice_id)s
WHERE id = %(id)s
  AND invoice_id IS NULL
"""


def set_invoice(conn, payment_id, invoice_id):
    return execute(conn, SET_INVOICE, {"id": payment_id, "invoice_id": invoice_id})
