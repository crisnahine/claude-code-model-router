"""Mail to customers. Another program sends what is in the table."""
from boxoffice import clock


def queue(conn, customer, subject, body):
    conn.execute(
        "INSERT INTO outbox (address, subject, body, queued_at) VALUES (?, ?, ?, ?)",
        (customer.email, subject, f"Dear {customer.name},\n\n{body}\n", clock.now()),
    )
