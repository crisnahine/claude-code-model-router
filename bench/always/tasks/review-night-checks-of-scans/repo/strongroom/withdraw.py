"""Withdrawing a scan. docs/withdrawals.md says what that means."""
from strongroom import clock, config, db, events, files, items, mail
from strongroom.errors import StoreError


def withdraw(conn, reference, number, why):
    item = items.get(conn, reference)
    scan = items.scan(conn, item, number)
    if scan["withdrawn_at"]:
        raise StoreError(f"scan {number} of {reference} was withdrawn already")
    if not why.strip():
        raise StoreError("a withdrawal needs a reason")
    with db.transaction(conn):
        conn.execute(
            "UPDATE scans SET withdrawn_at = ?, withdrawn_why = ? WHERE id = ?", (clock.to_text(clock.now()), why, scan["id"])
        )
        events.log(conn, "withdrawn", scan["id"])
        mail.queue(conn, config.ARCHIVISTS, "Scan withdrawn", f"Scan {number} of {items.label(item)} was withdrawn.")
    files.remove(files.path_of(scan["id"]))
