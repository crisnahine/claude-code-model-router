"""Runs the nightly jobs: `python3 -m shop.jobs.runner [name ...]`."""
import logging
import sys
import time

from shop import config, db
from shop.gateway import PaywickGateway
from shop.jobs import cancellations, low_stock, stuck_refunds

log = logging.getLogger("shop.jobs")

JOBS = {"cancellations": cancellations.run, "stuck_refunds": stuck_refunds.run, "low_stock": low_stock.run}


def run(conn, gateway, names):
    """Runs the jobs in turn and returns the names of those that ended with an exception."""
    failed = []
    for name in names:
        started = time.monotonic()
        try:
            count = JOBS[name](conn, gateway)
        except Exception:
            log.exception("%s stopped halfway", name)
            failed.append(name)
        else:
            log.info("%s: %d items in %.1f s", name, count, time.monotonic() - started)
    return failed


def main(argv):
    names = argv or list(JOBS)
    unknown = [name for name in names if name not in JOBS]
    if unknown:
        print(f"no such job: {', '.join(unknown)}. There are {', '.join(JOBS)}.", file=sys.stderr)
        return 2
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    conn = db.connect(config.DATABASE)
    try:
        return 1 if run(conn, PaywickGateway(), names) else 0
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
