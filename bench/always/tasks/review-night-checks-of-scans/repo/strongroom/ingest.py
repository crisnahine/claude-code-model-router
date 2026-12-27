"""Taking a new scan in."""
from pathlib import Path

from strongroom import clock, config, db, digests, events, files, items
from strongroom.errors import StoreError


def add_scan(conn, reference, source):
    """Put a file into the vault as the next scan of an item. The mirror gets it at night. Returns the scan's number."""
    item, source = items.get(conn, reference), Path(source)
    if not source.is_file() or source.stat().st_size == 0:
        raise StoreError(f"{source} isn't a file, or an empty one")
    digest, now = digests.of_file(source), clock.to_text(clock.now())
    with db.transaction(conn):
        number = conn.execute("SELECT COALESCE(MAX(number), 0) + 1 FROM scans WHERE item_id = ?", (item["id"],)).fetchone()[0]
        scan_id = conn.execute(
            "INSERT INTO scans (item_id, number, digest, algorithm, bytes, added_at) VALUES (?, ?, ?, ?, ?, ?)",
            (item["id"], number, digest, config.ALGORITHM, source.stat().st_size, now),
        ).lastrowid
        files.copy(source, files.path_of(scan_id))
        conn.execute("INSERT INTO copies (scan_id, place, written_at) VALUES (?, ?, ?)", (scan_id, config.VAULT, now))
        events.log(conn, "added", scan_id)
    return number
