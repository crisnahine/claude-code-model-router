"""The handling charges of a month: one for each move of pallets over a dock door or within a store."""
from .. import dates


def charges(store, month, rates):
    return [charge(move, rates) for move in store.scan("moves", "day", *dates.bounds(month))]


def charge(move, rates):
    pence = move["pallets"] * rates.on("move", move["kind"], move["customer"], move["day"])
    return {"id": move["id"], "customer": move["customer"], "site": move["site"], "day": move["day"], "pence": pence}
