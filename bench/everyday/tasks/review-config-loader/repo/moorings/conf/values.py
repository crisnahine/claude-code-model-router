"""Texts into numbers, times and lists. Each function raises ValueError for a text that isn't of its kind.
docs/config/values.md has the rules."""
import re
from decimal import Decimal

DECIMAL = re.compile(r"[+-]?[0-9]+(\.[0-9]+)?")
DURATION = re.compile(r"(?:([0-9]+)d)?(?:([0-9]+)h)?(?:([0-9]+)m(?!s))?(?:([0-9]+)s)?(?:([0-9]+)ms)?")
SIZE = re.compile(r"([0-9]+)([kmg]?)", re.IGNORECASE)
YES = ("yes", "true", "on", "1")
NO = ("no", "false", "off", "0")


def whole_number(text):
    return int(text, 0)


def decimal_number(text):
    if not DECIMAL.fullmatch(text):
        raise ValueError(text)
    return Decimal(text)


def yes_or_no(text):
    word = text.lower()
    if word not in YES + NO:
        raise ValueError(text)
    return word in YES


def duration(text):
    """Seconds."""
    if re.fullmatch("[0-9]+", text):
        return float(text)
    match = DURATION.fullmatch(text)
    if not text or not match:
        raise ValueError(text)
    days, hours, minutes, seconds, milliseconds = (int(part or 0) for part in match.groups())
    return ((days * 24 + hours) * 60 + minutes) * 60 + seconds + milliseconds / 1000


def size(text):
    """Bytes."""
    match = SIZE.fullmatch(text)
    if not match:
        raise ValueError(text)
    return int(match[1]) * {"": 1, "k": 1024, "m": 1024 ** 2, "g": 1024 ** 3}[match[2].lower()]


def entries(text):
    return [entry.strip() for entry in re.split("[,\n]", text) if entry.strip()]
