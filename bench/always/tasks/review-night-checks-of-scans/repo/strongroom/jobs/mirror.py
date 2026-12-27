"""Puts a second copy of new scans on the mirror."""
import time

from strongroom import clock, config, files


def run(conn):
    """Goes by the scans of the last days, so a night in which the mirror couldn't be reached is made up for."""
    rows = conn.execute(
        "SELECT id FROM scans WHERE added_at >= ? AND withdrawn_at IS NULL ORDER BY id",
        (clock.days_ago(config.MIRROR_LOOKS_BACK_DAYS),),
    ).fetchall()
    for row in rows:
        target = files.path_of(row["id"], config.MIRROR)
        if not target.exists():
            files.copy(files.path_of(row["id"]), target)
            time.sleep(config.PAUSE)
        conn.execute(
            "INSERT OR IGNORE INTO copies (scan_id, place, written_at) VALUES (?, ?, ?)",
            (row["id"], config.MIRROR, clock.to_text(clock.now())),
        )
