"""The handling charges of a month: one for each move of pallets over a dock door or within a store."""
from .. import dates
from ..rates import rate_on


def charges(store, month):
    found = []
    for day in dates.days(*dates.bounds(month)):
        for move in store.scan("moves", "day", day, day):
            found.append(charge(store, move))
    return found


def charge(store, move):
    pence = move["pallets"] * rate_on(store, "move", move["kind"], move["customer"], move["day"])
    return {"id": move["id"], "customer": move["customer"], "site": move["site"], "day": move["day"], "pence": pence}
