"""Copies and readers."""
import sqlite3

from loandesk import branches
from loandesk.errors import DeskError

KINDS = ("book", "new", "film", "music")


def add_copy(conn, barcode, kind, branch, title):
    if kind not in KINDS:
        raise DeskError(f"no kind {kind} (there are {', '.join(KINDS)})")
    try:
        conn.execute(
            "INSERT INTO copies (barcode, kind, branch, title) VALUES (?, ?, ?, ?)",
            (barcode, kind, branches.check(conn, branch), title),
        )
    except sqlite3.IntegrityError:
        raise DeskError(f"{barcode} is there already") from None


def add_reader(conn, number, name):
    try:
        conn.execute("INSERT INTO readers (number, name) VALUES (?, ?)", (number, name))
    except sqlite3.IntegrityError:
        raise DeskError(f"{number} is there already") from None


def copy(conn, barcode):
    row = conn.execute("SELECT * FROM copies WHERE barcode = ?", (barcode,)).fetchone()
    if row is None:
        raise DeskError(f"no copy {barcode}")
    return row


def reader(conn, number):
    row = conn.execute("SELECT * FROM readers WHERE number = ?", (number,)).fetchone()
    if row is None:
        raise DeskError(f"no reader {number}")
    return row
