"""Which copies are due for a check."""
from strongroom import clock, config

# SQLite puts NULL first, so what was never checked comes before the rest.
DUE = """
SELECT s.*, c.place, MAX(k.checked_at) AS last_check
FROM copies c
JOIN scans s ON s.id = c.scan_id
LEFT JOIN checks k ON k.scan_id = c.scan_id
GROUP BY c.id
HAVING last_check IS NULL
    OR c.state = 'damaged'
    OR last_check <= CASE c.place WHEN 'vault' THEN :vault ELSE :mirror END
ORDER BY last_check, c.id
"""


def due(conn):
    """The scans with the place of the copy that is due, in the order in which they are to be read."""
    return conn.execute(DUE, {place: clock.days_ago(days) for place, days in config.CHECK_EVERY_DAYS.items()}).fetchall()
