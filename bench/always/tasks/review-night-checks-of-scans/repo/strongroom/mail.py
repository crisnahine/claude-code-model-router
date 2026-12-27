"""The outbox."""
from strongroom import clock


def queue(conn, recipient, subject, body):
    conn.execute(
        "INSERT INTO outbox (queued_at, recipient, subject, body) VALUES (?, ?, ?, ?)",
        (clock.to_text(clock.now()), recipient, subject, body),
    )
