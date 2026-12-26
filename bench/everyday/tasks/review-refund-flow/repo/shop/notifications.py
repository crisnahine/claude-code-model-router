"""Mail. Nothing is sent here: the relay picks up what is in the outbox (docs/operations.md)."""
from shop import clock


def queue(conn, recipient, subject, body):
    conn.execute(
        "INSERT INTO outbox (recipient, subject, body, queued_at) VALUES (?, ?, ?, ?)",
        (recipient, subject, body, clock.to_text(clock.now())),
    )


def waiting(conn, recipient=None):
    """What the relay hasn't sent yet, as (recipient, subject, body)."""
    rows = conn.execute(
        "SELECT recipient, subject, body FROM outbox WHERE sent_at IS NULL AND (? IS NULL OR recipient = ?) ORDER BY id",
        (recipient, recipient),
    )
    return [tuple(row) for row in rows]
