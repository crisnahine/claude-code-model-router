"""Days, as the register writes them."""
import datetime as dt

from .errors import OarlistError


def parse(text):
    """The date that YYYY-MM-DD stands for."""
    try:
        day = dt.datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        raise OarlistError(f"{text!r} is not a date like 2026-10-31") from None
    if len(text) != 10:
        raise OarlistError(f"{text!r} is not a date like 2026-10-31")
    return day


def parse_or_none(text):
    return parse(text) if text else None


def age_on(born, day):
    """How many birthdays somebody has had by a day, that day included."""
    had_it = (day.month, day.day) >= (born.month, born.day)
    return day.year - born.year - (0 if had_it else 1)


def first_of_year(year):
    return dt.date(year, 1, 1)


def last_of_year(year):
    return dt.date(year, 12, 31)
