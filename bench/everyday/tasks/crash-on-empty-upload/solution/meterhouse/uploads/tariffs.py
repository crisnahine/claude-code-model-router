"""Tariff sheets of the suppliers. They come out of the suppliers' own programs, with semicolons, decimal commas and remarks."""
from meterhouse import amounts, periods
from meterhouse.errors import Refused
from meterhouse.uploads import body

COLUMNS = ("kind", "valid_from", "unit_price", "monthly_fee")
KINDS = ("power", "heat", "water")


def take(store, site, request, now):
    rows = _sheet(body.text_of(request))
    prices = {}
    for line, row in rows:
        kind = row.get("kind", "").lower()
        if kind not in KINDS:
            raise Refused("bad_row", line, problem=f"{kind!r} isn't one of {', '.join(KINDS)}.")
        if kind in prices:
            raise Refused("bad_row", line, problem=f"There are two prices for {kind}.")
        try:
            starts = periods.day(row.get("valid_from", "")).isoformat()
            prices[kind] = (starts, amounts.parse(row.get("unit_price", ""), 4, ","), amounts.parse(row.get("monthly_fee", ""), 2, ","))
        except ValueError as problem:
            raise Refused("bad_row", line, problem=f"{problem}.") from None
        if starts != rows[0][1]["valid_from"]:
            raise Refused("bad_row", line, problem="All prices of a sheet begin on the same day.")
    for kind, (starts, unit_price, monthly_fee) in prices.items():
        store.save_tariff(site, kind, starts, unit_price, monthly_fee)
    return {"rows": len(prices), "valid_from": rows[0][1]["valid_from"]}


def _sheet(text):
    """The number of its line and its cells by column, for each price."""
    lines = [
        (number, [cell.strip() for cell in line.split(";")])
        for number, line in enumerate(text.splitlines(), 1)
        if line.strip("; \t") and not line.startswith("#")
    ]
    (_, header), prices = body.header_and_rows(lines)
    names = body.named(header, COLUMNS)
    return [(number, dict(zip(names, cells))) for number, cells in prices]
