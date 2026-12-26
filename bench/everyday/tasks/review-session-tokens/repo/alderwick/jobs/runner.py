"""`python3 -m alderwick.jobs.runner [job ...]` runs the nightly jobs, or those that are named."""
import logging
import sys

from alderwick import config, db
from alderwick.jobs import monthly_invoices, purge_sessions, reminders

log = logging.getLogger("alderwick.jobs")

JOBS = {"purge_sessions": purge_sessions.run, "reminders": reminders.run, "monthly_invoices": monthly_invoices.run}


def run_all(conn, names):
    """Whether every job went well. One that fails doesn't keep the others from running."""
    well = True
    for name in names:
        try:
            log.info("%s: %d", name, JOBS[name](conn))
        except Exception:
            log.exception("%s failed", name)
            well = False
    return well


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    wanted = sys.argv[1:] or list(JOBS)
    if set(wanted) - set(JOBS):
        sys.exit(f"the jobs are {', '.join(JOBS)}")
    sys.exit(0 if run_all(db.open_database(config.DATABASE), wanted) else 1)
