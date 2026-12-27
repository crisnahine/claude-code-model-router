"""Replacing a damaged copy by the other one."""
from strongroom import clock, config, db, events, files
from strongroom.checks import verify


def repair(conn, scan, place):
    """Put the scan's other copy in the place of a damaged one. Returns whether the copy is good now."""
    other = config.MIRROR if place == config.VAULT else config.VAULT
    source = conn.execute("SELECT state FROM copies WHERE scan_id = ? AND place = ?", (scan["id"], other)).fetchone()
    if source is None or source["state"] != "good":
        return False
    try:
        files.set_aside(scan["id"], place)
        files.copy(files.path_of(scan["id"], other), files.path_of(scan["id"], place))
    except OSError as error:
        events.log(conn, "repair failed", scan["id"], f"{place}: {type(error).__name__}")
        return False
    result = verify.look(scan, place)
    with db.transaction(conn):
        verify.record(conn, scan, place, result)
        if result == verify.GOOD:
            conn.execute(
                "UPDATE copies SET written_at = ? WHERE scan_id = ? AND place = ?",
                (clock.to_text(clock.now()), scan["id"], place),
            )
            events.log(conn, "repaired", scan["id"], place)
    return result == verify.GOOD
