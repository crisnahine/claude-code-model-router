"""Mail to members and guests. It goes to the outbox, which the mail server empties."""
from alderwick import clock


def send(conn, to, subject, text):
    conn.execute(
        "INSERT INTO outbox (recipient, subject, text, at) VALUES (?, ?, ?, ?)", (to, subject, text, clock.text())
    )


def outbox(conn, to):
    """(subject, text) of what waits for an address, oldest first."""
    rows = conn.execute("SELECT subject, text FROM outbox WHERE recipient = ? ORDER BY id", (to,))
    return [tuple(row) for row in rows]
