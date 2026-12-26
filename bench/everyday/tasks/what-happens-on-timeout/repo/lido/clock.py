"""Time, behind an object, so a test can hold it."""
import time


class Clock:
    """Seconds since 1970, and a way to wait."""

    def now(self) -> float:
        return time.time()

    def sleep(self, seconds: float) -> None:
        time.sleep(seconds)


DAY = 24 * 60 * 60


def add_months(moment: float, months: int) -> float:
    """The same day and time so many months later, or the last day of that month if it has no such day."""
    t = time.gmtime(moment)
    year, month = divmod(t.tm_year * 12 + t.tm_mon - 1 + months, 12)
    month += 1
    leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
    last = [31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month - 1]
    day = min(t.tm_mday, last)
    return float(_seconds(year, month, day) + t.tm_hour * 3600 + t.tm_min * 60 + t.tm_sec) + moment % 1


def _seconds(year: int, month: int, day: int) -> int:
    # Days since 1970-01-01, counted from March so that a leap day comes last in its year.
    y = year - (month <= 2)
    era = y // 400
    in_era = y - era * 400
    in_year = (153 * (month + (-3 if month > 2 else 9)) + 2) // 5 + day - 1
    days = era * 146097 + in_era * 365 + in_era // 4 - in_era // 100 + in_year - 719468
    return days * DAY
