"""The week: seven trading days of a branch, a line for each."""
from collections import defaultdict
from datetime import date

from . import archive, branches, clock, orders, text

FIGURES = ("sales", "refunds", "gross")


def by_hour(found) -> dict:
    """The figures of each hour in which there was an order, by the moment at which the hour starts."""
    hours = defaultdict(list)
    for order in found:
        hours[order.placed_at.replace(minute=0, second=0)].append(order)
    return {hour: orders.count(some) for hour, some in hours.items()}


def report(data, branch_id: str, first: date) -> dict:
    branch = branches.get(data, branch_id)
    branches.require_open(branch, first)
    days = {day: dict.fromkeys(FIGURES, 0) for day in clock.days_from(first, 7)}
    for hour, figures in by_hour(archive.of_days(data, branch, first, max(days))).items():
        line = days[min(max(clock.day_of(branch, hour), first), max(days))]
        for name in FIGURES:
            line[name] += figures[name]
    return {"branch": branch.id, "first": str(first), "currency": branch.currency,
            "days": [{"date": str(day), **line} for day, line in days.items()],
            "gross": sum(line["gross"] for line in days.values())}


def show(data, made: dict) -> str:
    branch = branches.get(data, made["branch"])
    rows = [[d["date"], str(d["sales"]), str(d["refunds"]), text.money(d["gross"])] for d in made["days"]]
    return "\n".join([f"{branch.name}, seven trading days from {made['first']}", "",
                      text.table(["trading day", "sales", "refunds", branch.currency], rows, right={1, 2, 3}), "",
                      f"Gross {text.money(made['gross'])} {branch.currency}"])
