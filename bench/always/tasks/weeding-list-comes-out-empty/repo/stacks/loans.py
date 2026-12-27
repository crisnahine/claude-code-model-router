"""Lending, renewing and taking back. docs/loans.md has the rules."""
from stacks import branches, catalogue, dates, holds
from stacks.errors import StacksError

LOAN_DAYS = 21
RENEWALS = 2


def lend(conn, barcode, reader, branch, day):
    """Returns the day it is due."""
    copy = catalogue.copy(conn, barcode)
    if copy["status"] == "set aside":
        hold = holds.ready_for(conn, copy, reader)
        if hold is None:
            raise StacksError(f"{barcode} is set aside for somebody else")
        holds.set_status(conn, hold["id"], "collected")
    elif copy["status"] != "on shelf":
        raise StacksError(f"{barcode} is {copy['status']}")
    due = dates.plus_days(day, LOAN_DAYS)
    conn.execute(
        "INSERT INTO loans (copy_id, reader, branch, lent_on, due_on) VALUES (?, ?, ?, ?, ?)",
        (copy["id"], reader, branches.check(conn, branch), day, due),
    )
    catalogue.set_status(conn, copy["id"], "on loan")
    return due


def _open_loan(conn, copy):
    loan = conn.execute("SELECT * FROM loans WHERE copy_id = ? AND returned_on IS NULL", (copy["id"],)).fetchone()
    if loan is None:
        raise StacksError(f"{copy['barcode']} isn't on loan")
    return loan


def renew(conn, barcode, day):
    copy = catalogue.copy(conn, barcode)
    if copy["status"] == "withdrawn":
        raise StacksError(f"{barcode} was withdrawn")
    loan = _open_loan(conn, copy)
    if loan["renewed"] >= RENEWALS:
        raise StacksError(f"{barcode} was renewed {RENEWALS} times already")
    if holds.next_for(conn, copy) is not None:
        raise StacksError(f"somebody waits for {barcode}")
    due = dates.plus_days(day, LOAN_DAYS)
    conn.execute("UPDATE loans SET due_on = ?, renewed = renewed + 1 WHERE id = ?", (due, loan["id"]))
    return due


def take_back(conn, barcode, day):
    """Returns the hold that the copy is now set aside for, or None if it goes back on the shelf."""
    copy = catalogue.copy(conn, barcode)
    loan = _open_loan(conn, copy)
    conn.execute("UPDATE loans SET returned_on = ? WHERE id = ?", (day, loan["id"]))
    hold = holds.next_for(conn, copy)
    if hold is None:
        catalogue.set_status(conn, copy["id"], "on shelf")
        return None
    holds.set_status(conn, hold["id"], "ready")
    catalogue.set_status(conn, copy["id"], "set aside")
    return hold
