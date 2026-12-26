"""The rate card: what a customer pays on a day, or what a new customer would pay."""
from .. import dates, money, rates
from ..lookups import Customers

TITLES = {("storage", "chill"): "Chilled, a night", ("storage", "frozen"): "Frozen, a night",
          ("storage", "deep"): "Deep frozen, a night", ("move", "in"): "Pallet in", ("move", "out"): "Pallet out",
          ("move", "turn"): "Pallet turned", ("move", "blast"): "Pallet to blast freezer"}


def build(store, day, customer_id=None):
    dates.parse(day)
    card = rates.table_on(store, day, customer_id or rates.STANDARD)
    standard = rates.table_on(store, day)
    rows = [{"kind": kind, "code": code, "pence": pence, "own": standard.get((kind, code)) != pence}
            for (kind, code), pence in sorted(card.items())]
    return {"day": day, "customer": customer_id, "name": Customers(store).name(customer_id) if customer_id else None,
            "rows": rows}


def page(card):
    out = [f"Rates on {dates.spoken(card['day'])}" + (f" for {card['name']}" if card["name"] else ""), ""]
    out += [f"  {TITLES.get((row['kind'], row['code']), row['code']):28}{money.text(row['pence']):>9}"
            + ("  agreed" if row["own"] else "") for row in card["rows"]]
    return "\n".join(out) + "\n"
