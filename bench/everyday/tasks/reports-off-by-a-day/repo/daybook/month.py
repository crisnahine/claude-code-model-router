"""The month: all its trading days added up, with the VAT by rate."""
from . import archive, branches, clock, orders, text, vat
from .errors import DaybookError


def report(data, branch_id: str, month: str) -> dict:
    branch = branches.get(data, branch_id)
    day = clock.parse_date(f"{month}-01")
    days = [d for d in clock.days_of_month(day.year, day.month) if d >= branch.opened]
    if not days:
        raise DaybookError(f"{branch.id} opened on {branch.opened}")
    rates = vat.load(data, branch.country)
    found = archive.of_days(data, branch, days[0], days[-1])
    by_rate = {}
    for order in found:
        bps = rates.on(clock.day_of(branch, order.placed_at))
        line = by_rate.setdefault(bps, {"bps": bps, "gross": 0, "vat": 0})
        line["gross"] += order.signed
        line["vat"] += vat.of(order, bps)
    return {"branch": branch.id, "month": month, "currency": branch.currency, **orders.count(found),
            "vat": sum(line["vat"] for line in by_rate.values()), "rates": [by_rate[bps] for bps in sorted(by_rate)]}


def show(data, made: dict) -> str:
    branch = branches.get(data, made["branch"])
    rows = [[f"{r['bps'] / 100:.2f} %", text.money(r["gross"]), text.money(r["vat"])] for r in made["rates"]]
    return "\n".join([f"{branch.name}, trading days of {made['month']}", "",
                      f"{made['sales']} sales, {made['refunds']} refunds",
                      f"Gross {text.money(made['gross'])} {branch.currency}", "",
                      text.table(["VAT rate", "gross", "VAT"], rows, right={0, 1, 2})])
