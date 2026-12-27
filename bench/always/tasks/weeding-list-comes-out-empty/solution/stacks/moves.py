"""Copies that would be of more use at another branch. docs/moves.md says which."""
from collections import namedtuple

from stacks import branches, catalogue, dates
from stacks.errors import StacksError

QUIET_MONTHS = 12
BUSY_LOANS = 2

Move = namedtuple("Move", "barcode call_number title to loans")

IDLE = """
SELECT c.barcode, c.title_id, t.call_number, t.title
FROM copies c JOIN titles t ON t.id = c.title_id
WHERE c.branch = :branch
  AND c.status = 'on shelf'
  AND NOT EXISTS (SELECT 1 FROM loans l WHERE l.copy_id = c.id AND l.lent_on > :since)
  AND NOT EXISTS (SELECT 1 FROM holds h
                  WHERE h.status IN ('waiting', 'ready') AND (h.copy_id = c.id OR h.title_id = c.title_id))
"""

BUSIEST = """
SELECT l.branch, COUNT(*) AS loans
FROM loans l JOIN copies c ON c.id = l.copy_id
WHERE c.title_id = :title AND l.branch <> :branch AND l.lent_on > :since AND l.lent_on <= :day
GROUP BY l.branch
HAVING COUNT(*) >= :enough
ORDER BY loans DESC, l.branch
LIMIT 1
"""


def suggestions(conn, branch, day):
    since = dates.months_before(day, QUIET_MONTHS)
    found = []
    for copy in conn.execute(IDLE, {"branch": branch, "since": since}).fetchall():
        busy = conn.execute(
            BUSIEST,
            {"title": copy["title_id"], "branch": branch, "since": since, "day": day, "enough": BUSY_LOANS},
        ).fetchone()
        if busy:
            found.append(Move(copy["barcode"], copy["call_number"], copy["title"], busy["branch"], busy["loans"]))
    return sorted(found, key=lambda move: (move.to, move.call_number, move.barcode))


def move(conn, barcode, branch):
    copy = catalogue.copy(conn, barcode)
    branch = branches.check(conn, branch)
    if copy["status"] == "withdrawn":
        raise StacksError(f"{barcode} was withdrawn")
    if copy["branch"] == branch:
        raise StacksError(f"{barcode} belongs to {branches.name(conn, branch)} already")
    conn.execute("UPDATE copies SET branch = ? WHERE id = ?", (branch, copy["id"]))
