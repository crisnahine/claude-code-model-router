"""What the mail job asks: which trading day of each branch has ended last."""
from datetime import datetime, timedelta

from . import branches, clock, text


def report(data, moment: datetime) -> dict:
    days = {}
    for branch in branches.load(data).values():
        ended = clock.day_of(branch, moment) - timedelta(days=1)
        days[branch.id] = str(ended) if ended >= branch.opened else None
    return {"at": clock.format_moment(moment), "days": days}


def show(data, made: dict) -> str:
    rows = [[branch, day or "none yet"] for branch, day in made["days"].items()]
    return text.table(["branch", "last day that ended"], rows)
