"""Items and their scans."""
import sqlite3

from strongroom import clock
from strongroom.errors import StoreError


def add(conn, reference, title, closed_until=None):
    try:
        return conn.execute(
            "INSERT INTO items (reference, title, closed_until) VALUES (?, ?, ?)", (reference, title, closed_until)
        ).lastrowid
    except sqlite3.IntegrityError:
        raise StoreError(f"{reference} is there already") from None


def get(conn, reference):
    row = conn.execute("SELECT * FROM items WHERE reference = ?", (reference,)).fetchone()
    if row is None:
        raise StoreError(f"no item {reference}")
    return row


def is_closed(item):
    return item["closed_until"] is not None and clock.now().year <= item["closed_until"]


def label(item):
    """What can be said about an item in a mail or in the log."""
    return item["reference"] if is_closed(item) else f"{item['reference']} ({item['title']})"


def scans(conn, item):
    """The scans of an item that weren't withdrawn, the newest first."""
    return conn.execute(
        "SELECT * FROM scans WHERE item_id = ? AND withdrawn_at IS NULL ORDER BY number DESC", (item["id"],)
    ).fetchall()


def scan(conn, item, number):
    row = conn.execute("SELECT * FROM scans WHERE item_id = ? AND number = ?", (item["id"], number)).fetchone()
    if row is None:
        raise StoreError(f"{item['reference']} has no scan {number}")
    return row
