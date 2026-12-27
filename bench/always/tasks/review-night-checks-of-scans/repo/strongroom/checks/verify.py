"""Reading a copy and noting what came out."""
from strongroom import clock, db, digests, files

GOOD, ALTERED, MISSING, UNREADABLE = "good", "altered", "missing", "unreadable"


def look(scan, place):
    """Compare a copy with the digest of its scan. Returns one of the four results and notes nothing."""
    try:
        found = digests.of_file(files.path_of(scan["id"], place))
    except FileNotFoundError:
        return MISSING
    except OSError:
        return UNREADABLE
    return GOOD if found == scan["digest"] else ALTERED


def record(conn, scan, place, result):
    """Note the result of a check and mark the copy. To be called inside a transaction."""
    conn.execute(
        "INSERT INTO checks (scan_id, place, checked_at, result) VALUES (?, ?, ?, ?)",
        (scan["id"], place, clock.to_text(clock.now()), result),
    )
    conn.execute(
        "UPDATE copies SET state = ? WHERE scan_id = ? AND place = ?",
        ("good" if result == GOOD else "damaged", scan["id"], place),
    )


def check(conn, scan, place):
    """Read a copy and note the result, which is returned."""
    result = look(scan, place)
    with db.transaction(conn):
        record(conn, scan, place, result)
    return result
