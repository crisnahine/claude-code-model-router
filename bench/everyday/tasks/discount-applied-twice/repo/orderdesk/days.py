"""Days, and lists in which an entry holds from its day until the next one."""
import datetime as dt
import re

from .errors import DeskError


def parse(text):
    """The day as text again, if it is one. Days compare as text."""
    try:
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
            raise ValueError
        return dt.date.fromisoformat(text).isoformat()
    except ValueError:
        raise DeskError(f"{text!r} is not a day like 2026-11-20") from None


def parse_month(text):
    parse(f"{text}-01")
    return text


def in_force(entries, at):
    """The last entry whose `from` isn't after `at`, or None. Entries are sorted by `from`."""
    found = None
    for entry in entries:
        if entry["from"] > at:
            break
        found = entry
    return found
