"""The time, and how the databases hold it."""
import datetime as dt

OFFICE = dt.timezone(dt.timedelta(hours=1), "office")


def now():
    """The time on the office's clocks. Every service takes a clock, so a test can stop it."""
    return dt.datetime.now(OFFICE)


def stamp(moment):
    """A time as the databases hold it: as text, with its offset."""
    return moment.isoformat(timespec="seconds")


def read(text):
    return dt.datetime.fromisoformat(text)
