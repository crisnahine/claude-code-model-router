"""Deliveries, collections, and the runs of the drivers."""
from hirebook.db import execute, fetch_all, fetch_one

FOR_BOOKING = """
SELECT id, kind, planned_for, run_id, done_at, signed_by
FROM deliveries
WHERE booking_id = %(booking_id)s
ORDER BY planned_for, kind DESC
"""


def for_booking(conn, booking_id):
    return fetch_all(conn, FOR_BOOKING, {"booking_id": booking_id})


PLANNED_FOR = """
SELECT id, booking_id, kind, run_id
FROM deliveries
WHERE planned_for = %(day)s
ORDER BY kind, id
"""


def planned_for(conn, day):
    """All that has to go out or come back on a day, on a run already or not."""
    return fetch_all(conn, PLANNED_FOR, {"day": day})


WITHOUT_RUN = """
SELECT id, booking_id, kind, planned_for
FROM deliveries
WHERE run_id IS NULL
  AND planned_for BETWEEN %(first)s AND %(last)s
ORDER BY planned_for, booking_id
"""


def without_run(conn, first, last):
    return fetch_all(conn, WITHOUT_RUN, {"first": first, "last": last})


RUN_SHEET = """
SELECT d.id, d.kind, b.reference, s.name AS site, s.postcode, s.access_notes
FROM deliveries d
JOIN bookings b ON b.id = d.booking_id
JOIN sites s ON s.id = b.site_id
WHERE d.run_id = %(run_id)s
ORDER BY s.postcode
"""


def run_sheet(conn, run_id):
    """What the driver gets on the phone in the morning."""
    return fetch_all(conn, RUN_SHEET, {"run_id": run_id})


RUNS_ON = """
SELECT id, driver_id, vehicle_id
FROM runs
WHERE run_on = %(day)s
"""


def runs_on(conn, day):
    return fetch_all(conn, RUNS_ON, {"day": day})


RUN_OF_DRIVER = """
SELECT id, vehicle_id
FROM runs
WHERE driver_id = %(driver_id)s
  AND run_on = %(day)s
"""


def run_of_driver(conn, driver_id, day):
    return fetch_one(conn, RUN_OF_DRIVER, {"driver_id": driver_id, "day": day})


LAST_RUNS_OF_DRIVER = """
SELECT id, run_on, vehicle_id
FROM runs
WHERE driver_id = %(driver_id)s
ORDER BY run_on DESC
LIMIT %(count)s
"""


def last_runs_of_driver(conn, driver_id, count=10):
    return fetch_all(conn, LAST_RUNS_OF_DRIVER, {"driver_id": driver_id, "count": count})


DAYS_DRIVEN = """
SELECT driver_id, count(*) AS days
FROM runs
WHERE driver_id = ANY(%(driver_ids)s)
GROUP BY driver_id
"""


def days_driven(conn, driver_ids):
    """Days on the road per driver, for the bill of an agency."""
    return fetch_all(conn, DAYS_DRIVEN, {"driver_ids": sorted(driver_ids)})


ADD_RUN = """
INSERT INTO runs (run_on, driver_id, vehicle_id)
VALUES (%(day)s, %(driver_id)s, %(vehicle_id)s)
ON CONFLICT (run_on, driver_id) DO UPDATE SET vehicle_id = excluded.vehicle_id
RETURNING id
"""


def add_run(conn, day, driver_id, vehicle_id):
    return fetch_one(conn, ADD_RUN, {"day": day, "driver_id": driver_id, "vehicle_id": vehicle_id})["id"]


PUT_ON_RUN = """
UPDATE deliveries
SET run_id = %(run_id)s
WHERE id = ANY(%(ids)s)
  AND done_at IS NULL
"""


def put_on_run(conn, run_id, delivery_ids):
    return execute(conn, PUT_ON_RUN, {"run_id": run_id, "ids": sorted(delivery_ids)})


DRIVER_OF_USER = """
SELECT id, depot_id, agency, licence_expires_on
FROM drivers
WHERE user_id = %(user_id)s
"""


def driver_of_user(conn, user_id):
    return fetch_one(conn, DRIVER_OF_USER, {"user_id": user_id})


LICENCES_TO_RENEW = """
SELECT dr.id, dr.licence_no, dr.licence_expires_on
FROM drivers dr
WHERE dr.licence_expires_on < current_date + 60
ORDER BY dr.licence_expires_on
"""


def licences_to_renew(conn):
    return fetch_all(conn, LICENCES_TO_RENEW)
