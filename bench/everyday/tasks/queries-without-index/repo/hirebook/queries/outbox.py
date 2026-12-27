"""Mail and text messages, sent and still to send."""
from hirebook.db import execute, fetch_all

ADD = """
INSERT INTO outbox (channel, recipient, subject, body)
VALUES (%(channel)s, %(recipient)s, %(subject)s, %(body)s)
"""


def add(conn, channel, recipient, body, subject=None):
    return execute(conn, ADD, {"channel": channel, "recipient": recipient, "subject": subject, "body": body})


NEXT_BATCH = """
SELECT id, channel, recipient, subject, body
FROM outbox
WHERE sent_at IS NULL
  AND attempts < 5
ORDER BY created_at
LIMIT 50
FOR UPDATE SKIP LOCKED
"""


def next_batch(conn):
    return fetch_all(conn, NEXT_BATCH)


STUCK = """
SELECT id, channel, recipient, attempts, last_error
FROM outbox
WHERE sent_at IS NULL
  AND created_at < now() - interval '1 hour'
ORDER BY attempts DESC
"""


def stuck(conn):
    return fetch_all(conn, STUCK)


SENT_TO = """
SELECT id, channel, subject, created_at, sent_at
FROM outbox
WHERE recipient = %(recipient)s
ORDER BY created_at DESC
LIMIT 20
"""


def sent_to(conn, recipient):
    """The last messages to an address, for a customer who says that nothing came."""
    return fetch_all(conn, SENT_TO, {"recipient": recipient})


MARK_SENT = """
UPDATE outbox
SET sent_at = now(), attempts = attempts + 1, last_error = NULL
WHERE id = %(id)s
"""


def mark_sent(conn, message_id):
    return execute(conn, MARK_SENT, {"id": message_id})


MARK_FAILED = """
UPDATE outbox
SET attempts = attempts + 1, last_error = %(error)s
WHERE id = %(id)s
"""


def mark_failed(conn, message_id, error):
    return execute(conn, MARK_FAILED, {"id": message_id, "error": error[:500]})
