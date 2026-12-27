"""Lending, renewing and taking back. docs/loans.md has the rules."""
from collections import namedtuple

from loandesk import days, holds, opening, places, stock, stops
from loandesk.errors import DeskError

Terms = namedtuple("Terms", "days renewals")
TERMS = {"book": Terms(21, 2), "new": Terms(14, 0), "film": Terms(7, 1), "music": Terms(28, 2)}


def open_loan(conn, barcode):
    return conn.execute("SELECT * FROM loans WHERE barcode = ? AND back_on IS NULL", (barcode,)).fetchone()


def _due(conn, branch, day, terms):
    return opening.next_open(conn, branch, days.plus(day, terms.days))


def lend(conn, barcode, reader, branch, day):
    """Returns the day on which it is due."""
    copy, reader, branch = stock.copy(conn, barcode), stock.reader(conn, reader), places.check(conn, branch)
    if not opening.is_open(conn, branch, day):
        raise DeskError(f"{places.name(conn, branch)} is closed on {day}")
    if open_loan(conn, barcode):
        raise DeskError(f"{barcode} is on loan")
    hold = holds.ready_for(conn, barcode)
    if hold:
        if hold["reader"] != reader["number"]:
            raise DeskError(f"{barcode} is kept for {hold['reader']}")
        holds.end(conn, hold["id"], "collected")
    due = _due(conn, branch, day, TERMS[copy["kind"]])
    conn.execute(
        "INSERT INTO loans (barcode, reader, lent_at, lent_on, due_on) VALUES (?, ?, ?, ?, ?)",
        (barcode, reader["number"], branch, day, due),
    )
    return due


def renew(conn, barcode, day):
    """Returns the day on which it is due now."""
    copy, loan = stock.copy(conn, barcode), open_loan(conn, barcode)
    if loan is None:
        raise DeskError(f"{barcode} isn't on loan")
    terms = TERMS[copy["kind"]]
    if loan["renewals"] >= terms.renewals:
        raise DeskError(f"{barcode} can't be renewed any more")
    if holds.waiting(conn, barcode):
        raise DeskError(f"somebody waits for {barcode}")
    due = max(loan["due_on"], _due(conn, loan["lent_at"], day, terms))
    conn.execute("UPDATE loans SET due_on = ?, renewals = renewals + 1 WHERE id = ?", (due, loan["id"]))
    return due


def take_back(conn, barcode, branch, day):
    """Returns the hold that is ready with it, or None if it goes on the shelf."""
    stock.copy(conn, barcode)
    branch, loan = places.check(conn, branch), open_loan(conn, barcode)
    if stops.is_stop(conn, branch) and not opening.is_open(conn, branch, day):
        raise DeskError(f"the van isn't at {places.name(conn, branch)} on {day}")
    if loan is None:
        raise DeskError(f"{barcode} isn't on loan")
    conn.execute("UPDATE loans SET back_at = ?, back_on = ? WHERE id = ?", (branch, day, loan["id"]))
    return holds.hand_on(conn, barcode, day)


def of_reader(conn, number):
    stock.reader(conn, number)
    return conn.execute(
        """
        SELECT l.barcode, l.due_on, c.title FROM loans l JOIN copies c ON c.barcode = l.barcode
        WHERE l.reader = ? AND l.back_on IS NULL
        ORDER BY l.due_on, l.barcode
        """,
        (number,),
    ).fetchall()
