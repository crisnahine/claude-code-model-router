"""The feed files of an area: which have come in, which are loaded and which wait."""
import re
from typing import NamedTuple

NAME = re.compile(r"([a-z]+)-(\d{4})\.csv")


class Feed(NamedTuple):
    name: str
    number: int
    status: str
    batches_done: int
    attempts: int


def take_in(con, inbox, area):
    """Note every file of the area that is in the inbox for the first time."""
    with con:
        for path in sorted((inbox / area).glob("*.csv")):
            match = NAME.fullmatch(path.name)
            if match and match[1] == area:
                con.execute("INSERT OR IGNORE INTO feeds (name, area, number, status) VALUES (?, ?, ?, 'waiting')",
                            (path.name, area, int(match[2])))


def waiting(con, area):
    """The files that aren't loaded to the end, the next one first."""
    rows = con.execute("SELECT * FROM feeds WHERE area = ? AND status != 'loaded' ORDER BY number", (area,))
    return [Feed(**{name: row[name] for name in Feed._fields}) for row in rows]


def last_loaded(con, area):
    """The number of the last loaded file, or None for an area that never had one."""
    return con.execute("SELECT MAX(number) FROM feeds WHERE area = ? AND status = 'loaded'", (area,)).fetchone()[0]


def begin_attempt(con, feed):
    with con:
        con.execute("UPDATE feeds SET attempts = attempts + 1 WHERE name = ?", (feed.name,))
    return feed.attempts + 1


def set_status(con, feed, status):
    with con:
        con.execute("UPDATE feeds SET status = ? WHERE name = ?", (status, feed.name))


def release(con, name):
    with con:
        done = con.execute("UPDATE feeds SET status = 'waiting', attempts = 0 WHERE name = ? AND status = 'parked'",
                           (name,))
    return done.rowcount == 1
