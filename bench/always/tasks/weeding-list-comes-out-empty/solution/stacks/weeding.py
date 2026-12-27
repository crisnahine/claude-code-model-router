"""The list of copies that a branch may take off its shelves. docs/weeding.md says what belongs on it."""
from collections import namedtuple

from stacks import catalogue, dates
from stacks.errors import StacksError

OWNED_YEARS = 5
UNREAD_YEARS = 3

Candidate = namedtuple("Candidate", "barcode call_number title bought_on last_lent last_copy")

CANDIDATES = """
SELECT c.barcode, t.call_number, t.title, c.bought_on,
       (SELECT MAX(l.lent_on) FROM loans l WHERE l.copy_id = c.id) AS last_lent,
       (SELECT COUNT(*) FROM copies o
        WHERE o.title_id = c.title_id AND o.status NOT IN ('missing', 'withdrawn')) AS copies_left
FROM copies c JOIN titles t ON t.id = c.title_id
WHERE c.branch = :branch
  AND c.status = 'on shelf'
  AND c.bought_on <= :bought_until
  AND t.keep = 0
  AND NOT EXISTS (SELECT 1 FROM loans l WHERE l.copy_id = c.id AND l.lent_on > :unread_since)
  AND NOT EXISTS (SELECT 1 FROM holds h
                  WHERE h.status IN ('waiting', 'ready') AND (h.copy_id = c.id OR h.title_id = c.title_id))
ORDER BY t.call_number, c.barcode
"""


def candidates(conn, branch, day):
    rows = conn.execute(
        CANDIDATES,
        {
            "branch": branch,
            "bought_until": dates.years_before(day, OWNED_YEARS),
            "unread_since": dates.years_before(day, UNREAD_YEARS),
        },
    )
    return [
        Candidate(r["barcode"], r["call_number"], r["title"], r["bought_on"], r["last_lent"], r["copies_left"] == 1)
        for r in rows
    ]


def withdraw(conn, barcode):
    copy = catalogue.copy(conn, barcode)
    if copy["status"] in ("on loan", "set aside", "withdrawn"):
        raise StacksError(f"{barcode} is {copy['status']}")
    catalogue.set_status(conn, copy["id"], "withdrawn")
