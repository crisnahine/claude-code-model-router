"""On which days a branch is open. A stop of the van is open on the days of its visits."""
from loandesk import days, stops
from loandesk.errors import DeskError

LOOK_AHEAD = 400


def all_closed(conn, day):
    """Whether it is a closing day of all branches, on which the van doesn't drive."""
    return conn.execute("SELECT 1 FROM closing_days WHERE day = ? AND branch IS NULL", (day,)).fetchone() is not None


def is_open(conn, branch, day):
    if stops.is_stop(conn, branch):
        return stops.is_visited(conn, branch, day)
    weekday = conn.execute(
        "SELECT 1 FROM open_weekdays WHERE branch = ? AND weekday = ?", (branch, days.weekday(day))
    ).fetchone()
    return weekday is not None and not is_closing_day(conn, branch, day)


def is_closing_day(conn, branch, day):
    return conn.execute(
        "SELECT 1 FROM closing_days WHERE day = ? AND (branch IS NULL OR branch = ?)", (day, branch)
    ).fetchone() is not None


def next_open(conn, branch, day):
    """The day itself if the branch is open then, or else the first day after it on which it is."""
    for ahead in range(LOOK_AHEAD):
        found = days.plus(day, ahead)
        if is_open(conn, branch, found):
            return found
    raise DeskError(f"{branch} isn't open at all after {day}")


def nth_open_after(conn, branch, day, count):
    """The day on which the branch is open for the count-th time after a day, which doesn't count itself."""
    for _ in range(count):
        day = next_open(conn, branch, days.plus(day, 1))
    return day
