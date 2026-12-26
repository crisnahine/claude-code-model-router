"""Customers and the people who work for them."""
from hirebook.db import contains, execute, fetch_all, fetch_one, starts_with

_COLUMNS = "id, company_code, account_no, name, email, phone, tax_no, credit_limit_cents, credit_hold, closed_at"

GET = f"""
SELECT {_COLUMNS}
FROM customers
WHERE id = %(id)s
"""


def get(conn, customer_id):
    return fetch_one(conn, GET, {"id": customer_id})


BY_ACCOUNT_NO = f"""
SELECT {_COLUMNS}
FROM customers
WHERE account_no = %(account_no)s
ORDER BY company_code
"""


def by_account_no(conn, account_no):
    """What the desk types while the customer is on the phone. There can be one in each company."""
    return fetch_all(conn, BY_ACCOUNT_NO, {"account_no": account_no.strip().upper()})


BY_COMPANY_AND_ACCOUNT = f"""
SELECT {_COLUMNS}
FROM customers
WHERE account_no = %(account_no)s
  AND company_code = %(company_code)s
"""


def by_company_and_account(conn, company_code, account_no):
    return fetch_one(conn, BY_COMPANY_AND_ACCOUNT, {"company_code": company_code, "account_no": account_no})


BY_EMAIL = f"""
SELECT {_COLUMNS}
FROM customers
WHERE email = %(email)s
  AND closed_at IS NULL
"""


def by_email(conn, email):
    """Who wrote this mail? Customer care's inbox asks for each message that comes in."""
    return fetch_all(conn, BY_EMAIL, {"email": email})


SEARCH = """
SELECT id, company_code, account_no, name, phone
FROM customers
WHERE lower(name) LIKE %(pattern)s
  AND closed_at IS NULL
ORDER BY name
LIMIT 20
"""


def search(conn, text):
    """The search box, from the third letter on."""
    return fetch_all(conn, SEARCH, {"pattern": starts_with(text.strip().lower())})


SEARCH_ALL_FIELDS = """
SELECT id, company_code, account_no, name, phone
FROM customers
WHERE lower(name) LIKE %(pattern)s
   OR lower(email) LIKE %(pattern)s
   OR phone LIKE %(pattern)s
ORDER BY name
LIMIT 100
"""


def search_all_fields(conn, text):
    """The long search page, for when the search box finds nothing."""
    return fetch_all(conn, SEARCH_ALL_FIELDS, {"pattern": contains(text.strip().lower())})


ADD = """
INSERT INTO customers (company_code, account_no, name, email, phone, tax_no, credit_limit_cents)
VALUES (%(company_code)s, %(account_no)s, %(name)s, %(email)s, %(phone)s, %(tax_no)s, %(credit_limit_cents)s)
RETURNING id
"""


def add(conn, **fields):
    return fetch_one(conn, ADD, fields)["id"]


SET_CREDIT_HOLD = """
UPDATE customers
SET credit_hold = %(hold)s
WHERE id = ANY(%(ids)s)
  AND credit_hold <> %(hold)s
"""


def set_credit_hold(conn, customer_ids, hold):
    return execute(conn, SET_CREDIT_HOLD, {"ids": sorted(customer_ids), "hold": hold})


CLOSE_IDLE = """
UPDATE customers
SET closed_at = now()
WHERE closed_at IS NULL
  AND created_at < now() - interval '3 years'
  AND NOT EXISTS (
      SELECT 1
      FROM bookings b
      WHERE b.customer_id = customers.id
        AND b.ends_on >= current_date - 1095
  )
"""


def close_idle(conn):
    """Close the accounts that haven't hired for three years."""
    return execute(conn, CLOSE_IDLE)


CONTACTS = """
SELECT id, name, email, phone, role
FROM contacts
WHERE customer_id = %(customer_id)s
ORDER BY name
"""


def contacts(conn, customer_id):
    return fetch_all(conn, CONTACTS, {"customer_id": customer_id})
