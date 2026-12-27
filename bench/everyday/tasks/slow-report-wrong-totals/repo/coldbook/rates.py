"""What a night in store and a move cost. Section 2 of docs/month-report.md has the rules."""

STANDARD = "*"

_kept = {}


def rate_on(store, kind, code, customer_id, day):
    """Pence for one night (kind "storage") or for one pallet moved (kind "move") on this day."""
    key = (kind, code, customer_id)
    if key not in _kept:
        own = _in_force(store, kind, code, customer_id, day)
        _kept[key] = own if own is not None else _in_force(store, kind, code, STANDARD, day)
    return _kept[key]


def _in_force(store, kind, code, customer_id, day):
    rows = [row for row in store.scan("rates", "customer", customer_id, customer_id)
            if row["kind"] == kind and row["code"] == code and row["from"] <= day]
    return max(rows, key=lambda row: row["from"])["pence"] if rows else None


def table_on(store, day, customer_id=STANDARD):
    """Every rate in force on a day, as {(kind, code): pence}, for the rate card."""
    found = {}
    for owner in dict.fromkeys((STANDARD, customer_id)):
        for row in sorted(store.scan("rates", "customer", owner, owner), key=lambda row: row["from"]):
            if row["from"] <= day:
                found[owner, row["kind"], row["code"]] = row["pence"]
    card = {key[1:]: pence for key, pence in found.items() if key[0] == STANDARD}
    card.update({key[1:]: pence for key, pence in found.items() if key[0] != STANDARD and pence is not None})
    return card
