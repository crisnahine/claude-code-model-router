"""Deletes what is left of withdrawn scans when their time is over. docs/withdrawals.md has the rule."""
from strongroom import clock, config, db, events, files


def run(conn):
    rows = conn.execute(
        """
        SELECT s.id FROM scans s
        WHERE s.withdrawn_at < ? AND EXISTS (SELECT 1 FROM copies c WHERE c.scan_id = s.id)
        ORDER BY s.id
        """,
        (clock.days_ago(config.PURGE_AFTER_DAYS),),
    ).fetchall()
    for row in rows:
        files.remove(files.path_of(row["id"]))
        for path in files.in_quarantine(row["id"]):
            files.remove(path)
        with db.transaction(conn):
            conn.execute("DELETE FROM copies WHERE scan_id = ?", (row["id"],))
            events.log(conn, "purged", row["id"])
