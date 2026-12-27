"""The audit log: who changed money or stock, and when."""
from shop import clock


def record(conn, who, what, ref, detail=""):
    """Adds a line. `who` is a caller's id. Written in the same transaction as the change that it is about."""
    conn.execute(
        "INSERT INTO audit_log (at, who, what, ref, detail) VALUES (?, ?, ?, ?, ?)",
        (clock.to_text(clock.now()), who, what, ref, detail),
    )


def of(conn, ref):
    rows = conn.execute("SELECT at, who, what, detail FROM audit_log WHERE ref = ? ORDER BY id", (ref,))
    return [tuple(row) for row in rows]
