"""When we remind a customer of an unpaid invoice (docs/operations.md, "Reminders")."""
import datetime as dt
from dataclasses import dataclass
from typing import List

from tollbook.periods import ONE_DAY

PAYMENT_DAYS = 14
# days after the due date, what we send, the smallest open amount in cents that is worth it
STEPS = ((3, "friendly", 100), (14, "reminder", 500), (28, "final", 500), (42, "suspend", 2_000))
SATURDAY = 5


@dataclass(frozen=True)
class Reminder:
    day: dt.date
    kind: str


def due_date(issued: dt.date) -> dt.date:
    return issued + dt.timedelta(days=PAYMENT_DAYS)


def _working_day(day: dt.date) -> dt.date:
    """`day`, or the Monday after it when it falls on a weekend."""
    while day.weekday() >= SATURDAY:
        day += ONE_DAY
    return day


def schedule(issued: dt.date, open_cents: int) -> List[Reminder]:
    """Every reminder an invoice gets if nobody pays, in order. An open amount too small for a step skips that step."""
    due = due_date(issued)
    found: List[Reminder] = []
    for after, kind, smallest in STEPS:
        if open_cents < smallest:
            continue
        day = _working_day(due + dt.timedelta(days=after))
        if found and day <= found[-1].day:
            day = _working_day(found[-1].day + ONE_DAY)
        found.append(Reminder(day, kind))
    return found


def next_step(issued: dt.date, open_cents: int, today: dt.date) -> str:
    """What is due today or was missed last: a kind from STEPS, or "" while there's nothing to send."""
    due = [r.kind for r in schedule(issued, open_cents) if r.day <= today]
    return due[-1] if due else ""
