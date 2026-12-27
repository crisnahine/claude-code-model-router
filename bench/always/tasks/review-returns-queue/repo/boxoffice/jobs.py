"""What cron runs every minute."""
import logging
import sys

from boxoffice import clock, db, offers

log = logging.getLogger(__name__)


def release_baskets(conn):
    """Puts seats back on sale that nobody bought in time. Selling doesn't wait for this: it looks at the time itself."""
    conn.execute(
        "UPDATE seats SET status = 'free', held_by = NULL, held_until = NULL WHERE status = 'held' AND held_until <= ?",
        (clock.now(),),
    )


JOBS = (release_baskets, offers.run_out)


def run(conn):
    """Runs each job. One that fails is logged and doesn't keep the others from running."""
    for job in JOBS:
        try:
            job(conn)
        except Exception:
            log.exception("%s failed", job.__name__)


if __name__ == "__main__":
    connection = db.connect(sys.argv[1])
    run(connection)
    connection.close()
