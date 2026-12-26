"""The nightly clean-up. App.nightly runs it; docs/runbook.md says when."""
from datetime import timedelta

from stallbook.clock import to_text

KEEP_EVENTS = timedelta(days=14)
KEEP_NOTICES = timedelta(days=30)
KEEP_DEAD_BOOKINGS = timedelta(days=400)


def run(app):
    """Delete what is old enough. Returns how much went, by kind."""
    now = app.clock.now()
    return {
        "events": prune_events(app, to_text(now - KEEP_EVENTS)),
        "notices": prune_notices(app, to_text(now - KEEP_NOTICES)),
        "bookings": prune_bookings(app, to_text(now - KEEP_DEAD_BOOKINGS)),
        "webhook_deliveries": app.deliveries.prune(),
    }


def prune_events(app, before):
    """Events are for the readers of the log. Once each reader has passed one, it goes after two weeks; the audit log
    has its copy."""
    with app.db.transaction():
        return app.db.execute("DELETE FROM events WHERE occurred_at < ? AND seq <= ?",
                              (before, app.events.slowest_cursor())).rowcount


def prune_notices(app, before):
    with app.db.transaction():
        return app.db.execute("DELETE FROM notices WHERE sent_at IS NOT NULL AND sent_at < ?", (before,)).rowcount


def prune_bookings(app, before):
    """Holds that ran out, and bookings cancelled before they had an invoice."""
    with app.db.transaction():
        return app.db.execute(
            "DELETE FROM bookings WHERE status IN ('expired', 'cancelled') AND created_at < ?"
            " AND id NOT IN (SELECT booking_id FROM invoices)", (before,)).rowcount
