"""The nightly run, at 02:30. Each step has a transaction of its own, so one that fails leaves the others alone."""
import argparse
import datetime
import logging
import sys

from hirebook import db
from hirebook.queries import assets, bookings, booking_lines, customers, inspections, invoices, reports, users
from hirebook.services import billing
from hirebook.services import bookings as booking_service

log = logging.getLogger("hirebook.nightly")


def steps(today):
    return [
        ("sessions", users.delete_expired),
        ("overdue", invoices.becomes_overdue),
        ("holds", billing.hold_late_payers),
        ("idle customers", customers.close_idle),
        ("reminders", lambda conn: booking_service.remind(conn, today + datetime.timedelta(days=1))),
        ("wrong dates", lambda conn: len(bookings.end_before_start(conn))),
        ("forgotten lines", lambda conn: len(booking_lines.forgotten(conn))),
        ("missed inspections", lambda conn: len(assets.inspection_missed(conn))),
        ("never inspected", lambda conn: len(inspections.never_done(conn))),
        ("customers twice", lambda conn: len(reports.same_tax_no(conn))),
    ]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="roll every step back")
    args = parser.parse_args(argv)
    failed = 0
    for name, step in steps(datetime.date.today()):
        try:
            with db.connect(job=True) as conn:
                log.info("%s: %s", name, step(conn))
                if args.dry_run:
                    conn.rollback()
        except Exception:
            log.exception("%s failed", name)
            failed += 1
    return 1 if failed else 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    sys.exit(main())
