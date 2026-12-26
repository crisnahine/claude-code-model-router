"""The work of the mechanics."""
from hirebook.db import execute, fetch_all, fetch_one

IN_PROGRESS = """
SELECT j.id, j.asset_id, j.fault_id, j.mechanic_id, j.started_at
FROM workshop_jobs j
WHERE j.depot_id = %(depot_id)s
  AND j.finished_at IS NULL
ORDER BY j.started_at
"""


def in_progress(conn, depot_id):
    return fetch_all(conn, IN_PROGRESS, {"depot_id": depot_id})


FINISHED_IN_DEPOT = """
SELECT j.id, j.asset_id, j.finished_at, j.cost_cents
FROM workshop_jobs j
WHERE j.depot_id = %(depot_id)s
  AND j.finished_at >= %(since)s
ORDER BY j.finished_at
"""


def finished_in_depot(conn, depot_id, since):
    return fetch_all(conn, FINISHED_IN_DEPOT, {"depot_id": depot_id, "since": since})


FOR_FAULT = """
SELECT id, mechanic_id, started_at, finished_at, cost_cents
FROM workshop_jobs
WHERE fault_id = %(fault_id)s
"""


def for_fault(conn, fault_id):
    return fetch_all(conn, FOR_FAULT, {"fault_id": fault_id})


FOR_ASSET = """
SELECT id, fault_id, started_at, finished_at, cost_cents
FROM workshop_jobs
WHERE asset_id = %(asset_id)s
ORDER BY started_at DESC
"""


def for_asset(conn, asset_id):
    """The second tab of the machine card."""
    return fetch_all(conn, FOR_ASSET, {"asset_id": asset_id})


COST_OF_REPAIRS = """
SELECT sum(j.cost_cents) AS cents
FROM workshop_jobs j
JOIN faults f ON f.id = j.fault_id
WHERE f.asset_id = %(asset_id)s
  AND f.status = 'fixed'
"""


def cost_of_repairs(conn, asset_id):
    return fetch_one(conn, COST_OF_REPAIRS, {"asset_id": asset_id})["cents"] or 0


START = """
INSERT INTO workshop_jobs (asset_id, fault_id, depot_id, mechanic_id)
VALUES (%(asset_id)s, %(fault_id)s, %(depot_id)s, %(mechanic_id)s)
RETURNING id
"""


def start(conn, asset_id, depot_id, mechanic_id, fault_id=None):
    return fetch_one(conn, START, {"asset_id": asset_id, "fault_id": fault_id, "depot_id": depot_id,
                                   "mechanic_id": mechanic_id})["id"]


FINISH = """
UPDATE workshop_jobs
SET finished_at = now(), cost_cents = %(cost_cents)s
WHERE id = %(id)s
  AND finished_at IS NULL
"""


def finish(conn, job_id, cost_cents):
    return execute(conn, FINISH, {"id": job_id, "cost_cents": cost_cents})
