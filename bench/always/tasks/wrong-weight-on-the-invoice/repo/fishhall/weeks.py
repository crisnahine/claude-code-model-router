"""Weeks go from Monday to Sunday and have the numbers of ISO 8601, such as 2026-W46."""
import datetime
import re

MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def week_of(day):
    year, week, _ = datetime.date.fromisoformat(day).isocalendar()
    return f"{year}-W{week:02}"


def checked(text):
    if not re.fullmatch(r"\d{4}-W\d{2}", text):
        raise ValueError(f"{text} isn't a week such as 2026-W46")
    return text


def short(day):
    """12 Nov"""
    date = datetime.date.fromisoformat(day)
    return f"{date.day:2} {MONTHS[date.month - 1]}"
