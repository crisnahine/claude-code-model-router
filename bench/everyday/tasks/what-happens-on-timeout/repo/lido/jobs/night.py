"""What happens each night at three: Cardanell's file, orders nobody paid, memberships that are over.

    python3 -m lido.jobs.night /var/spool/cardanell/2026-11-03.csv
"""
import csv
import logging
import sys

from lido.clock import DAY
from lido.services import gift_cards, mail

log = logging.getLogger("lido.jobs")


def book_file(app, lines) -> dict:
    """Read Cardanell's list of what it has collected: slip;result;cents. How many of each result."""
    counts = {"collected": 0, "refused": 0, "unknown": 0}
    for slip, result, cents in csv.reader(lines, delimiter=";"):
        with app.db.transaction() as tx:
            found = tx.find("payments", provider="cardanell", remote_id=slip, status="submitted")
            if len(found) != 1 or found[0]["amount"] != int(cents):
                log.error("slip %s over %s fits no payment", slip, cents)
                counts["unknown"] += 1
                continue
            tx.update("payments", found[0]["id"], status="settled" if result == "collected" else "failed")
        counts["collected" if result == "collected" else "refused"] += 1
        if result == "collected" and found[0]["purpose"] == "gift_card":
            gift_cards.release(app, found[0]["id"])
    return counts


def expire_orders(app, after: float = 2 * DAY) -> int:
    """Close the orders that were left open."""
    limit = app.clock.now() - after
    with app.db.transaction() as tx:
        old = [order for order in tx.find("orders", status="open") if order["created_at"] < limit]
        for order in old:
            tx.update("orders", order["id"], status="expired")
    return len(old)


def lapse_memberships(app) -> int:
    """End the memberships whose last day is over, and tell those who might think that theirs goes on."""
    now = app.clock.now()
    ended = 0
    with app.db.transaction() as tx:
        for status in ("active", "grace", "cancelled"):
            for membership in tx.find("memberships", status=status):
                if membership["valid_until"] < now:
                    tx.update("memberships", membership["id"], status="lapsed")
                    ended += 1
                    if status != "cancelled":
                        customer = tx.get("customers", membership["customer_id"])
                        mail.queue(tx, "membership_lapsed", customer["email"], ended=membership["valid_until"])
    return ended


if __name__ == "__main__":
    import os

    from lido.app import create
    the_app = create(dsn=os.environ["LIDO_DSN"])
    with open(sys.argv[1], encoding="ascii", newline="") as handle:
        print("Cardanell:", book_file(the_app, handle))
    print("orders expired:", expire_orders(the_app))
    print("memberships ended:", lapse_memberships(the_app))
