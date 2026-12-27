"""Closing days. docs/closing-days.md has the rules."""
from loandesk import branches, holds, opening, stops
from loandesk.errors import DeskError


def close(conn, day, reason, branch=None):
    """Close one branch or all of them on a day. Returns how many loans got another day."""
    if branch is None:
        codes = [code for code, _, _ in branches.listed(conn)]
    else:
        codes = [branches.check(conn, branch)]
    if all(opening.is_closing_day(conn, code, day) for code in codes):
        raise DeskError(f"{day} is a closing day already")
    conn.execute("INSERT INTO closing_days (day, branch, reason) VALUES (?, ?, ?)", (day, branch, reason))
    moved = 0
    for code in codes:
        moved += conn.execute(
            "UPDATE loans SET due_on = ? WHERE lent_at = ? AND due_on = ? AND back_on IS NULL",
            (opening.next_open(conn, code, day), code, day),
        ).rowcount
        holds.work_out_again(conn, code)
    if branch is None:
        for code in stops.codes(conn):
            moved += stops.visits_changed(conn, code, day)
    return moved
