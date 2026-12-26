"""The week: seven trading days of a branch, a line for each."""
from collections import defaultdict
from datetime import date, timedelta

from . import archive, branches, clock, orders, text


def report(data, branch_id: str, first: date) -> dict:
    branch = branches.get(data, branch_id)
    branches.require_open(branch, first)
    last = first + timedelta(days=6)
    by_day = defaultdict(list)
    for order in archive.of_days(data, branch, first, last):
        by_day[clock.day_of(branch, order.placed_at)].append(order)
    days = {day: orders.count(by_day[day]) for day in clock.days_from(first, 7)}
    return {"branch": branch.id, "first": str(first), "currency": branch.currency,
            "days": [{"date": str(day), **line} for day, line in days.items()],
            "gross": sum(line["gross"] for line in days.values())}


def show(data, made: dict) -> str:
    branch = branches.get(data, made["branch"])
    rows = [[d["date"], str(d["sales"]), str(d["refunds"]), text.money(d["gross"])] for d in made["days"]]
    return "\n".join([f"{branch.name}, seven trading days from {made['first']}", "",
                      text.table(["trading day", "sales", "refunds", branch.currency], rows, right={1, 2, 3}), "",
                      f"Gross {text.money(made['gross'])} {branch.currency}"])
