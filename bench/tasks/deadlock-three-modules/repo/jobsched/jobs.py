"""The shape of a job record. A job is a plain dict that its queue mutates under the queue's lock."""
from . import config

QUEUED, RUNNING, DONE, DEAD = "queued", "running", "done", "dead"


def new_job(job_id, queue, kind, payload, now):
    return {"id": job_id, "queue": queue, "kind": kind, "payload": dict(payload), "state": QUEUED, "tries": 0,
            "worker": None, "run_at": now, "submitted": now, "error": None, "units": 1}


def backoff(tries):
    """Seconds a job waits after its `tries`-th failure."""
    return config.BACKOFF_BASE ** tries
