"""What happened to the scans."""
from strongroom import clock


def log(conn, what, scan_id=None, note=""):
    conn.execute(
        "INSERT INTO events (at, what, scan_id, note) VALUES (?, ?, ?, ?)", (clock.to_text(clock.now()), what, scan_id, note)
    )


def count(conn, what, month):
    """How often something happened in a month, such as 2026-11."""
    return conn.execute("SELECT COUNT(*) FROM events WHERE what = ? AND at LIKE ? || '-%'", (what, month)).fetchone()[0]
