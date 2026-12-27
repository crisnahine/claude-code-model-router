"""The numbers of a month."""
from strongroom import events


def month(conn, name):
    """[(text, number)] for a month such as 2026-11. What is stored is counted as it is now."""
    copies, size = conn.execute(
        "SELECT COUNT(*), COALESCE(SUM(s.bytes), 0) FROM copies c JOIN scans s ON s.id = c.scan_id"
    ).fetchone()
    checks, bad = conn.execute(
        "SELECT COUNT(*), COALESCE(SUM(result <> 'good'), 0) FROM checks WHERE checked_at LIKE ? || '-%'", (name,)
    ).fetchone()
    damaged = conn.execute("SELECT COUNT(*) FROM copies WHERE state = 'damaged'").fetchone()[0]
    return [
        ("scans added", events.count(conn, "added", name)),
        ("scans handed out", events.count(conn, "delivered", name)),
        ("scans withdrawn", events.count(conn, "withdrawn", name)),
        ("copies stored now", copies),
        ("bytes stored now", size),
        ("checks made", checks),
        ("checks that weren't good", bad),
        ("copies repaired", events.count(conn, "repaired", name)),
        ("copies damaged now", damaged),
    ]
