"""Days and times as the files and the printed pages have them."""
from datetime import date, timedelta

WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November",
          "December")
ONE = timedelta(days=1)


def day(text):
    """2026-11-02 as a date."""
    return date.fromisoformat(text.strip())


def short(value):
    """Mon 2 Nov"""
    return f"{WEEKDAYS[value.weekday()]} {value.day} {MONTHS[value.month - 1][:3]}"


def long(value):
    """2 November 2026"""
    return f"{value.day} {MONTHS[value.month - 1]} {value.year}"


def span(first, last):
    """Mon 2 Nov, or Mon 2 Nov to Wed 4 Nov"""
    return short(first) if first == last else f"{short(first)} to {short(last)}"


def clock(text):
    """18:30 as minutes since midnight."""
    hours, minutes = text.split(":")
    return int(hours) * 60 + int(minutes)


def on_clock(minutes):
    return f"{minutes // 60:02}:{minutes % 60:02}"


def month(text):
    """2026-11 as its first and its last day."""
    year, number = (int(part) for part in text.split("-"))
    first = date(year, number, 1)
    after = date(year + number // 12, number % 12 + 1, 1)
    return first, after - ONE
