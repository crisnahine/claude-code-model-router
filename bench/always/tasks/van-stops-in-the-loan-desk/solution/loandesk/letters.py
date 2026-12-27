"""Letters to readers who don't bring a copy back. docs/letters.md has the rules."""
from loandesk import days, opening, stops

FIRST_AFTER, LAST_AFTER = 7, 28
# For a loan from a stop: the day after so many visits
FIRST_VISIT, LAST_VISIT = 1, 3


def going_out(conn, day):
    """(which letter, loan) for each one that goes out on a day, by barcode."""
    out = []
    at_stops = conn.execute(
        """
        SELECT l.*, r.name FROM loans l JOIN readers r ON r.number = l.reader
        WHERE l.back_on IS NULL AND l.due_on < ? AND l.lent_at IN (SELECT code FROM stops)
        """,
        (day,),
    ).fetchall()
    for which, count in (("first", FIRST_VISIT), ("last", LAST_VISIT)):
        for row in at_stops:
            if days.plus(opening.nth_open_after(conn, row["lent_at"], row["due_on"], count), 1) == day:
                out.append((which, row))
    for which, after in (("first", FIRST_AFTER), ("last", LAST_AFTER)):
        rows = conn.execute(
            """
            SELECT l.*, r.name FROM loans l JOIN readers r ON r.number = l.reader
            WHERE l.back_on IS NULL AND l.due_on = ? AND l.lent_at NOT IN (SELECT code FROM stops)
            """,
            (days.plus(day, -after),),
        )
        out += [(which, row) for row in rows]
    return sorted(out, key=lambda letter: letter[1]["barcode"])
