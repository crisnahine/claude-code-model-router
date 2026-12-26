"""Calendar months, the periods that Meterhouse bills."""
import calendar
import datetime
import re
from dataclasses import dataclass


@dataclass(frozen=True, order=True)
class Month:
    year: int
    number: int

    @classmethod
    def parse(cls, text):
        """`2026-11`. ValueError for anything else."""
        found = re.fullmatch(r"([0-9]{4})-([0-9]{2})", text)
        if not found or not 1 <= int(found[2]) <= 12 or int(found[1]) < 1:
            raise ValueError(f"{text!r} isn't a month like 2026-11")
        return cls(int(found[1]), int(found[2]))

    @classmethod
    def of(cls, day):
        return cls(day.year, day.month)

    @property
    def first(self):
        return datetime.date(self.year, self.number, 1)

    @property
    def last(self):
        return datetime.date(self.year, self.number, calendar.monthrange(self.year, self.number)[1])

    def before(self):
        return Month(self.year - 1, 12) if self.number == 1 else Month(self.year, self.number - 1)

    def __str__(self):
        return f"{self.year:04d}-{self.number:02d}"


def day(text):
    """An ISO date, `2026-11-30`, with nothing around it. ValueError for anything else."""
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
        raise ValueError(f"{text!r} isn't a date like 2026-11-30")
    try:
        return datetime.date.fromisoformat(text)
    except ValueError:
        raise ValueError(f"{text!r} isn't a day of the calendar") from None
