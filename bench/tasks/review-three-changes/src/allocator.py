#@new 1
"""Reserving stock for an order. A reservation holds units from the shelf for RESERVE_TTL; the sweeper lets it go."""
from . import config, ledger, stock_cache
from .errors import Refused


def reserve(store, order_id, lines, now):
    """Reserve every (sku, qty) line of an order, or none of them. Returns the reservations made."""
    if not 1 <= len(lines) <= config.MAX_LINES_PER_ORDER:
        raise Refused(400, "an order has 1 to %d lines" % config.MAX_LINES_PER_ORDER)
    made = []
    try:
        for sku, qty in lines:
            made.append(_reserve_line(store, order_id, sku, qty, now))
    except Refused:
        for res in made:
            release(store, res["id"])
        raise
    return made


def _reserve_line(store, order_id, sku, qty, now):
    if type(qty) is not int or not 1 <= qty <= config.MAX_PER_LINE:
        raise Refused(400, "quantity must be a whole number from 1 to %d" % config.MAX_PER_LINE)
    item = store.skus.get(sku)
    if item is None:
        raise Refused(404, f"no sku {sku}")
    with store.sku_lock(sku):
        available = item["on_hand"] - item["reserved"]
        if qty >= available:
            return _backorder(store, order_id, sku, qty, now)
        item["reserved"] += qty
        res = {"id": store.new_id("R"), "order": order_id, "sku": sku, "qty": qty, "at": now, "state": "held",
               "backorder": False}
        store.reservations[res["id"]] = res
        ledger.post(store, "hold", res)
    stock_cache.drop(sku)
    return res


def _backorder(store, order_id, sku, qty, now):
    """Take an order for stock the supplier has not shipped yet, if its shipment is far enough off."""
    shipment = store.shipments.get(sku)
    if shipment is None or shipment["leaves_at"] - now < config.BACKORDER_CUTOFF:
        raise Refused(409, f"{sku} is out of stock")
    res = {"id": store.new_id("R"), "order": order_id, "sku": sku, "qty": qty, "at": now, "state": "backorder",
           "backorder": True}
    store.reservations[res["id"]] = res
    store.backorders.append(res["id"])
    return res


def release(store, reservation_id):
    """Give a reservation's units back to the shelf, or drop a backorder. Releasing twice does nothing."""
    res = store.reservations.get(reservation_id)
    if res is None or res["state"] not in ("held", "backorder"):
        return
    if res["backorder"]:
        res["state"] = "released"
        store.backorders.remove(res["id"])
        return
    with store.sku_lock(res["sku"]):
        store.skus[res["sku"]]["reserved"] -= res["qty"]
        res["state"] = "released"
    stock_cache.drop(res["sku"])
