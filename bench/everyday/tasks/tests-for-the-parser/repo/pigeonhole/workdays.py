"""Working days, and the last day for a first answer (docs/answer-times.md)."""
import datetime
import json
from pathlib import Path

ANSWER_DAYS = {"repairs": 2, "rents": 5, "office": 5}
LAST_HOUR = 16
ONE_DAY = datetime.timedelta(days=1)


def holidays(path):
    """All days off in the file, as a set of dates."""
    years = json.loads(Path(path).read_text(encoding="utf-8"))
    return {datetime.date.fromisoformat(day) for days in years.values() for day in days}


def is_workday(day, off):
    return day.weekday() < 5 and day not in off


def next_workday(day, off):
    """The first working day after this one."""
    day += ONE_DAY
    while not is_workday(day, off):
        day += ONE_DAY
    return day


def day_zero(received, off):
    """The day from which we count."""
    if is_workday(received.date(), off) and received.hour < LAST_HOUR:
        return received.date()
    return next_workday(received.date(), off)


def answer_by(received, team, off, urgent=False):
    """The last day on which a first answer is in time."""
    day = day_zero(received, off)
    for _ in range(0 if urgent else ANSWER_DAYS[team]):
        day = next_workday(day, off)
    return day


def in_time(case, off, urgent=False):
    """Whether the first answer came in time. None while there is no answer."""
    answered = case.first_answer()
    return None if answered is None else answered.date() <= answer_by(case.received, case.team, off, urgent)
