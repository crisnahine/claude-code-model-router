"""Checks that run before a handler."""
import functools


def admin_only(handler):
    @functools.wraps(handler)
    def wrapped(self, user, body, now, *args):
        if not user["admin"]:
            return 403, {"error": "admin only"}
        return handler(self, user, body, now, *args)
    return wrapped


def order_owner(handler):
    """Look up the order the path names and let only its buyer through. The handler gets the order."""
    @functools.wraps(handler)
    def wrapped(self, user, body, now, order_id):
        with self.store.lock:
            order = self.store.orders.get(order_id)
        if order is None:
            return 404, {"error": "no such order"}
        if order["buyer"] != user["name"]:
            return 403, {"error": "not your order"}
        return handler(self, user, body, now, order)
    return wrapped
