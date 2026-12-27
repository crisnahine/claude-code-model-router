"""The stops of the van and its visits. docs/mobile-library.md has the rules."""
import csv
import datetime
import re

from loandesk import days, holds, opening
from loandesk.errors import DeskError

COLUMNS = ["stop", "name", "first_visit", "every_weeks", "arrives", "leaves"]
TIME = re.compile(r"([01]\d|2[0-3]):[0-5]\d")


def is_stop(conn, code):
    return conn.execute("SELECT 1 FROM stops WHERE code = ?", (code,)).fetchone() is not None


def get(conn, code):
    row = conn.execute("SELECT * FROM stops WHERE code = ?", (code,)).fetchone()
    if row is None:
        raise DeskError(f"no stop {code}")
    return row


def codes(conn):
    return [row["code"] for row in conn.execute("SELECT code FROM stops ORDER BY code")]


def add_from(conn, path):
    """All stops of a timetable, or none. Returns how many."""
    try:
        with open(path, encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh))
    except (OSError, UnicodeDecodeError, csv.Error) as error:
        raise DeskError(f"{path} can't be read: {error}") from None
    taken = {row["code"] for row in conn.execute("SELECT code FROM branches UNION SELECT code FROM stops")}
    for n, row in enumerate(rows, 1):
        wrong = _wrong(row, taken)
        if wrong:
            raise DeskError(f"stop {n} of {path}: {wrong}")
        taken.add(row["stop"])
        conn.execute(
            "INSERT INTO stops (code, name, first_visit, every_weeks, arrives, leaves) VALUES (?, ?, ?, ?, ?, ?)",
            [row[column] for column in COLUMNS],
        )
    return len(rows)


def _wrong(row, taken):
    if set(row) != set(COLUMNS) or None in row.values():
        return f"the columns are {', '.join(COLUMNS)}"
    if not re.fullmatch(r"[A-Z]{3}", row["stop"]):
        return f"{row['stop']} isn't three capital letters"
    if row["stop"] in taken:
        return f"{row['stop']} is taken"
    try:
        days.parse(row["first_visit"])
    except DeskError as error:
        return str(error)
    if not re.fullmatch(r"[1-8]", row["every_weeks"]):
        return f"every {row['every_weeks']} weeks isn't from 1 to 8"
    if not TIME.fullmatch(row["arrives"]) or not TIME.fullmatch(row["leaves"]) or row["leaves"] < row["arrives"]:
        return f"not times: {row['arrives']} to {row['leaves']}"
    return None


def _round_day(conn, stop, day):
    """The day of the round whose visit is planned for this day at present, or None."""
    changed = conn.execute(
        "SELECT round_day FROM changed_visits WHERE stop = ? AND planned_for = ?", (stop["code"], day)
    ).fetchone()
    if changed:
        return changed["round_day"]
    since = (datetime.date.fromisoformat(day) - datetime.date.fromisoformat(stop["first_visit"])).days
    if since < 0 or since % (7 * stop["every_weeks"]):
        return None
    away = conn.execute("SELECT 1 FROM changed_visits WHERE stop = ? AND round_day = ?", (stop["code"], day)).fetchone()
    return None if away else day


def is_visited(conn, code, day):
    return _round_day(conn, get(conn, code), day) is not None and not opening.all_closed(conn, day)


def cancel(conn, code, day):
    """Returns how many loans got another day."""
    return _change(conn, code, day, None)


def move(conn, code, day, new_day):
    """Returns how many loans got another day."""
    stop = get(conn, code)
    if opening.all_closed(conn, new_day):
        raise DeskError(f"{new_day} is a closing day")
    if _round_day(conn, stop, new_day):
        raise DeskError(f"another visit to {code} is planned for {new_day}")
    return _change(conn, code, day, new_day)


def _change(conn, code, day, new_day):
    round_day = _round_day(conn, get(conn, code), day)
    if round_day is None:
        raise DeskError(f"no visit to {code} is planned for {day}")
    conn.execute(
        "INSERT OR REPLACE INTO changed_visits (stop, round_day, planned_for) VALUES (?, ?, ?)", (code, round_day, new_day)
    )
    return visits_changed(conn, code, day)


def visits_changed(conn, code, day):
    """The van doesn't come on this day any more. Returns how many loans were due on it and got another day."""
    holds.work_out_again(conn, code)
    return conn.execute(
        "UPDATE loans SET due_on = ? WHERE lent_at = ? AND due_on = ? AND back_on IS NULL",
        (opening.nth_open_after(conn, code, day, 1), code, day),
    ).rowcount


def next_visits(conn, code, day, count):
    found = []
    for _ in range(count):
        found.append(opening.next_open(conn, code, day))
        day = days.plus(found[-1], 1)
    return found


def sheet(conn, day):
    """(stop, holds to hand out, loans that should come back) for each visit of a day, in the order of the round."""
    out = []
    for stop in conn.execute("SELECT * FROM stops ORDER BY arrives, code").fetchall():
        if not is_visited(conn, stop["code"], day):
            continue
        hand_out = conn.execute(
            """
            SELECT h.*, r.name FROM holds h JOIN readers r ON r.number = h.reader
            WHERE h.pickup = ? AND h.status = 'ready' AND h.ready_on < ? AND h.keep_until >= ?
            ORDER BY h.barcode
            """,
            (stop["code"], day, day),
        ).fetchall()
        due_back = conn.execute(
            """
            SELECT l.*, r.name FROM loans l JOIN readers r ON r.number = l.reader
            WHERE l.lent_at = ? AND l.back_on IS NULL AND l.due_on <= ?
            ORDER BY l.due_on, l.barcode
            """,
            (stop["code"], day),
        ).fetchall()
        out.append((stop, hand_out, due_back))
    return out
