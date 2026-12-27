"""Moments are text such as 2026-12-22T14:10, which sorts as time does. How long something ran is whole minutes."""
import re
from datetime import datetime

from ropeyard.errors import BookError


def moment(text):
    try:
        return datetime.strptime(text, "%Y-%m-%dT%H:%M").strftime("%Y-%m-%dT%H:%M")
    except ValueError:
        raise BookError(f"{text!r} isn't a time such as 2026-12-22T14:10") from None


def now():
    return datetime.now().strftime("%Y-%m-%dT%H:%M")


def end_of(day):
    """The last minute of a day, or of a month."""
    try:
        datetime.strptime(day, "%Y-%m-%d" if day.count("-") == 2 else "%Y-%m")
    except ValueError:
        raise BookError(f"{day!r} isn't a day such as 2026-12-22 or a month such as 2026-12") from None
    return f"{day}T23:59" if day.count("-") == 2 else f"{day}-31T23:59"  # text sorts right for shorter months, too


def month_of(at):
    return at[:7]


def minutes(text):
    found = re.fullmatch(r"(\d+):([0-5]\d)", text)
    if not found:
        raise BookError(f"{text!r} isn't a time of running such as 8:15")
    return int(found[1]) * 60 + int(found[2])


def hours(count):
    return f"{count // 60}:{count % 60:02}"
