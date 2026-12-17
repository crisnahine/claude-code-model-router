"""Takes jobs off the queue and runs them."""
from .errors import Permanent, Transient

PENDING = []
DEAD = []


def run_one(job, handler):
    try:
        handler(job)
    except Transient:
        PENDING.append(job)
    except Permanent:
        DEAD.append(job)
