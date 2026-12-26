"""What a night in store and a move cost. Section 2 of docs/month-report.md has the rules."""
from bisect import bisect_right

STANDARD = "*"


class Rates:
    """The rates of the store as they are now, for as many questions as a report has."""

    def __init__(self, store):
        self._steps = {}
        for row in sorted(store.scan("rates", "id"), key=lambda row: row["from"]):
            days, pence = self._steps.setdefault((row["kind"], row["code"], row["customer"]), ([], []))
            days.append(row["from"])
            pence.append(row["pence"])

    def on(self, kind, code, customer_id, day):
        """Pence for one night (kind "storage") or for one pallet moved (kind "move") on this day."""
        own = self._in_force(kind, code, customer_id, day)
        return own if own is not None else self._in_force(kind, code, STANDARD, day)

    def _in_force(self, kind, code, customer_id, day):
        days, pence = self._steps.get((kind, code, customer_id), ((), ()))
        place = bisect_right(days, day)
        return pence[place - 1] if place else None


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
