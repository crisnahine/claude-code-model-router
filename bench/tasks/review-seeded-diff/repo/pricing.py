"""What an order costs, in cents, and promo codes."""
from store import Refused

MAX_PER_ORDER = 10
FEE_BP = 250


def add_promo(store, code, percent, max_uses):
    if type(code) is not str or not code:
        raise ValueError("a promo code is some text")
    if type(percent) is not int or not 1 <= percent <= 100:
        raise ValueError("percent must be 1 to 100")
    if type(max_uses) is not int or max_uses < 1:
        raise ValueError("max_uses must be at least 1")
    with store.lock:
        store.promos[code] = {"code": code, "percent": percent, "uses": 0, "max_uses": max_uses}


def redeem_promo(store, code):
    """Count one use of a promo code and return its discount in percent. No code is a 0% discount."""
    if code is None:
        return 0
    with store.lock:
        promo = store.promos.get(code)
        if promo is None:
            raise Refused(400, "unknown promo code")
        if promo["uses"] >= promo["max_uses"]:
            raise Refused(409, "this promo code is used up")
        promo["uses"] += 1
        return promo["percent"]


def release_promo(store, code):
    if code is None:
        return
    with store.lock:
        store.promos[code]["uses"] -= 1


def quote(price, qty, percent):
    if type(qty) is not int or not 1 <= qty <= MAX_PER_ORDER:
        raise Refused(400, f"qty must be 1 to {MAX_PER_ORDER}")
    subtotal = price * qty
    discount = subtotal * percent // 100
    fee = (subtotal - discount) * FEE_BP // 10_000
    return {"subtotal": subtotal, "discount": discount, "fee": fee, "total": subtotal - discount + fee}


def refund_amount(order):
    """What a refund pays back to the card."""
    return order["total"]
