"""The places we deliver to."""
from hirebook.db import execute, fetch_all, fetch_one, starts_with

GET = """
SELECT id, customer_id, name, postcode, access_notes
FROM sites
WHERE id = %(id)s
"""


def get(conn, site_id):
    return fetch_one(conn, GET, {"id": site_id})


FOR_CUSTOMER = """
SELECT id, name, postcode, access_notes
FROM sites
WHERE customer_id = %(customer_id)s
ORDER BY name
"""


def for_customer(conn, customer_id):
    return fetch_all(conn, FOR_CUSTOMER, {"customer_id": customer_id})


BY_NAME = """
SELECT s.id, s.name, s.postcode, s.customer_id
FROM sites s
WHERE s.name = %(name)s
ORDER BY s.postcode
"""


def by_name(conn, name):
    """A driver reads the name off the gate and wants to know whose site it is."""
    return fetch_all(conn, BY_NAME, {"name": name})


IN_POSTCODE_AREA = """
SELECT id, customer_id, name, postcode
FROM sites
WHERE postcode LIKE %(area)s
ORDER BY postcode
"""


def in_postcode_area(conn, area):
    """All sites in an area, such as 'LS12'. Dispatch uses it to fill a truck that has room left."""
    return fetch_all(conn, IN_POSTCODE_AREA, {"area": starts_with(area.replace(" ", "").upper())})


ADD = """
INSERT INTO sites (customer_id, name, postcode, access_notes)
VALUES (%(customer_id)s, %(name)s, %(postcode)s, %(access_notes)s)
RETURNING id
"""


def add(conn, customer_id, name, postcode, access_notes=None):
    return fetch_one(conn, ADD, {"customer_id": customer_id, "name": name,
                                 "postcode": postcode.replace(" ", "").upper(), "access_notes": access_notes})["id"]


SET_ACCESS_NOTES = """
UPDATE sites
SET access_notes = %(notes)s
WHERE id = %(id)s
"""


def set_access_notes(conn, site_id, notes):
    return execute(conn, SET_ACCESS_NOTES, {"id": site_id, "notes": notes})
