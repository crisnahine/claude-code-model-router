#@new 1
"""The sweeper: a job that runs every minute and lets go of reservations that were never turned into a sale."""
from . import config, stock_cache


def sweep(store, now):
    """Expire every held reservation older than RESERVE_TTL and return how many were expired."""
    expired = 0
    for res in list(store.reservations.values()):
        if res["state"] != "held" or now - res["at"] < config.RESERVE_TTL:
            continue
        with store.sku_lock(res["sku"]):
            item = store.skus[res["sku"]]
            item["reserved"] -= res["qty"]
            item["on_hand"] += res["qty"]
            res["state"] = "expired"
        stock_cache.drop(res["sku"])
        expired += 1
    return expired


def sweep_backorders(store, now):
    """Drop the backorders whose shipment has left without them; return the ids dropped."""
    gone = []
    for res_id in list(store.backorders):
        res = store.reservations[res_id]
        shipment = store.shipments.get(res["sku"])
        if shipment is None or shipment["leaves_at"] <= now:
            res["state"] = "lapsed"
            store.backorders.remove(res_id)
            gone.append(res_id)
    return gone
