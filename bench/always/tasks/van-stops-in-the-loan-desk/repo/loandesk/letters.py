"""Letters to readers who don't bring a copy back. docs/letters.md has the rules."""
from loandesk import days

FIRST_AFTER, LAST_AFTER = 7, 28


def going_out(conn, day):
    """(which letter, loan) for each one that goes out on a day, by barcode."""
    out = []
    for which, after in (("first", FIRST_AFTER), ("last", LAST_AFTER)):
        rows = conn.execute(
            """
            SELECT l.*, r.name FROM loans l JOIN readers r ON r.number = l.reader
            WHERE l.back_on IS NULL AND l.due_on = ?
            """,
            (days.plus(day, -after),),
        )
        out += [(which, row) for row in rows]
    return sorted(out, key=lambda letter: letter[1]["barcode"])
