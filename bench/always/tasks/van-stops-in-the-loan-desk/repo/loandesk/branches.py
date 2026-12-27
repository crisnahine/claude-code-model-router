"""The branches."""
from loandesk import days
from loandesk.errors import DeskError


def check(conn, code):
    row = conn.execute("SELECT code FROM branches WHERE code = ?", (code,)).fetchone()
    if row is None:
        raise DeskError(f"no branch {code}")
    return row["code"]


def name(conn, code):
    return conn.execute("SELECT name FROM branches WHERE code = ?", (code,)).fetchone()["name"]


def listed(conn):
    """(code, name, weekdays as text), by code."""
    out = []
    for row in conn.execute("SELECT code, name FROM branches ORDER BY code").fetchall():
        open_on = conn.execute("SELECT weekday FROM open_weekdays WHERE branch = ? ORDER BY weekday", (row["code"],))
        out.append((row["code"], row["name"], " ".join(days.WEEKDAYS[r["weekday"]] for r in open_on)))
    return out
