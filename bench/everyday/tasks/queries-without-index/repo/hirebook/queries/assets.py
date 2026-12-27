"""The machines we own."""
from hirebook.db import execute, fetch_all, fetch_one

_CARD = "a.id, a.serial_no, a.model_id, a.depot_id, a.status, a.hours_run, a.inspection_due_on"

GET = f"""
SELECT {_CARD}, a.purchased_on, a.retired_on
FROM assets a
WHERE a.id = %(id)s
"""


def get(conn, asset_id):
    return fetch_one(conn, GET, {"id": asset_id})


BY_SERIAL = f"""
SELECT {_CARD}
FROM assets a
WHERE a.serial_no = %(serial_no)s
"""


def by_serial(conn, serial_no):
    """From the bar code on the machine."""
    return fetch_one(conn, BY_SERIAL, {"serial_no": serial_no})


BY_SERIAL_TYPED = f"""
SELECT {_CARD}
FROM assets a
WHERE replace(upper(a.serial_no), '-', '') = %(serial_no)s
"""


def by_serial_typed(conn, serial_no):
    """The same number typed by hand, with or without its dashes."""
    return fetch_all(conn, BY_SERIAL_TYPED, {"serial_no": serial_no.upper().replace("-", "")})


IN_DEPOT = f"""
SELECT {_CARD}, m.name AS model, m.category
FROM assets a
JOIN asset_models m ON m.id = a.model_id
WHERE a.depot_id = %(depot_id)s
  AND a.status = %(status)s
ORDER BY m.category, m.name
"""


def in_depot(conn, depot_id, status="in"):
    return fetch_all(conn, IN_DEPOT, {"depot_id": depot_id, "status": status})


WITH_STATUS = f"""
SELECT {_CARD}
FROM assets a
WHERE a.status = %(status)s
ORDER BY a.serial_no
"""


def with_status(conn, status):
    """Every machine with this status, all depots together, for the stock count."""
    return fetch_all(conn, WITH_STATUS, {"status": status})


OF_MODEL = f"""
SELECT {_CARD}
FROM assets a
WHERE a.model_id = %(model_id)s
  AND a.status <> 'retired'
"""


def of_model(conn, model_id):
    return fetch_all(conn, OF_MODEL, {"model_id": model_id})


INSPECTION_DUE = f"""
SELECT {_CARD}
FROM assets a
WHERE a.retired_on IS NULL
  AND a.inspection_due_on <= current_date + %(days)s::integer
ORDER BY a.depot_id, a.inspection_due_on
"""


def inspection_due(conn, days=14):
    return fetch_all(conn, INSPECTION_DUE, {"days": days})


INSPECTION_MISSED = f"""
SELECT {_CARD}
FROM assets a
WHERE a.status <> 'retired'
  AND a.inspection_due_on < current_date
ORDER BY a.inspection_due_on
"""


def inspection_missed(conn):
    """The list that goes to the safety officer on Monday."""
    return fetch_all(conn, INSPECTION_MISSED)


PAGE = f"""
SELECT {_CARD}
FROM assets a
WHERE (%(depot_id)s::bigint IS NULL OR a.depot_id = %(depot_id)s)
ORDER BY a.serial_no
LIMIT %(size)s OFFSET %(skip)s
"""


def page(conn, number, size=50, depot_id=None):
    """One page of the machines list, for one depot or for all."""
    return fetch_all(conn, PAGE, {"depot_id": depot_id, "size": size, "skip": (number - 1) * size})


ADD_HOURS = """
UPDATE assets
SET hours_run = hours_run + %(hours)s
WHERE id = %(id)s
"""


def add_hours(conn, asset_id, hours):
    return execute(conn, ADD_HOURS, {"id": asset_id, "hours": hours})


SET_STATUS = """
UPDATE assets
SET status = %(status)s,
    retired_on = CASE WHEN %(status)s = 'retired' THEN current_date ELSE retired_on END
WHERE id = ANY(%(ids)s)
"""


def set_status(conn, asset_ids, status):
    return execute(conn, SET_STATUS, {"ids": sorted(asset_ids), "status": status})
