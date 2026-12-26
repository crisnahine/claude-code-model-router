"""The daily report: one trading day of one branch, order by order."""
from datetime import date

from . import archive, branches, clock, orders, text, vat


def report(data, branch_id: str, day: date) -> dict:
    branch = branches.get(data, branch_id)
    branches.require_open(branch, day)
    starts, ends = clock.bounds(branch, day)
    found = archive.between(data, branch, starts, ends)
    bps = vat.load(data, branch.country).on(day)
    return {"branch": branch.id, "date": str(day), "currency": branch.currency,
            "starts": clock.format_moment(starts), "ends": clock.format_moment(ends),
            "orders": [{"order": o.number, "source": o.source, "placed_at": clock.format_moment(o.placed_at),
                        "kind": o.kind, "total": o.total} for o in found],
            **orders.count(found), "vat": sum(vat.of(o, bps) for o in found)}


def show(data, made: dict) -> str:
    branch = branches.get(data, made["branch"])
    starts, ends = clock.parse_moment(made["starts"]), clock.parse_moment(made["ends"])
    rows = [[clock.local_text(branch, clock.parse_moment(o["placed_at"])), o["order"], o["source"], o["kind"],
             text.money(o["total"] if o["kind"] == "sale" else -o["total"])] for o in made["orders"]]
    lines = [f"{branch.name}, trading day {made['date']}",
             f"{clock.local_text(branch, starts)} to {clock.local_text(branch, ends)}, {branch.zone.key}", "",
             text.table(["time", "order", "source", "kind", branch.currency], rows, right={4}), "",
             f"{made['sales']} sales, {made['refunds']} refunds", f"Gross {text.money(made['gross'])} {branch.currency}",
             f"VAT in it {text.money(made['vat'])} {branch.currency}"]
    return "\n".join(lines)
