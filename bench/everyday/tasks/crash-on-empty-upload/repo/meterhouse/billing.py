"""What each tenant pays for a month."""
from meterhouse import amounts, consumption

UNITS = {"power": "kWh", "heat": "kWh", "water": "m3"}


def bill(store, site, unit, month):
    """The bill of whoever has the unit on the last day of the month, or None if it is empty then.

    A line without a use or a price is open: it isn't in the total, and the bill isn't complete."""
    tenant = next((t for t in store.tenants(site, on=month.last.isoformat()) if t["unit"] == unit), None)
    if tenant is None:
        return None
    lines = [_line(store, site, meter, month) for meter in store.meters(site, unit).values()]
    return {
        "unit": unit,
        "tenant": tenant["name"],
        "month": str(month),
        "lines": lines,
        "total": sum(line["amount"] or 0 for line in lines),
        "complete": all(line["amount"] is not None for line in lines),
    }


def _line(store, site, meter, month):
    used = consumption.used(store, meter["number"], month)
    tariff = store.tariff_on(site, meter["kind"], month.first.isoformat())
    amount = None
    if used is not None and tariff is not None:
        amount = amounts.cost(used, tariff["unit_price"]) + tariff["monthly_fee"]
    return {"meter": meter["number"], "kind": meter["kind"], "used": used, "amount": amount}


def bills(store, site, month):
    units = sorted({meter["unit"] for meter in store.meters(site).values()})
    return [made for made in (bill(store, site, unit, month) for unit in units) if made]


def statement(made, site):
    """A bill as the text that goes into the tenant's mail."""
    out = [f"{site['name']}, {site['street']}", f"Unit {made['unit']}: {made['tenant']}", f"Statement for {made['month']}", ""]
    for line in made["lines"]:
        used = "no reading" if line["used"] is None else f"{amounts.show(line['used'], 3)} {UNITS[line['kind']]}"
        amount = "open" if line["amount"] is None else amounts.show(line["amount"], 2)
        out.append(f"{line['kind']:<6} {line['meter']:<12} {used:>18} {amount:>10}")
    out += ["", f"{'Total in EUR':<38} {amounts.show(made['total'], 2):>10}"]
    if not made["complete"]:
        out.append("Lines marked as open follow with the next statement.")
    return "\n".join(out) + "\n"
