"""Request handlers for the box office and online sales."""
import logging
import re
import time

import auth
import boxoffice
import events
import gateway
import orders
import pages
import refunds
import seats
import transfers
from store import Refused

log = logging.getLogger("api")

PUBLIC = {"list_events", "view_event"}

ROUTES = [
    ("POST", r"/events", "create_event"),
    ("GET", r"/events", "list_events"),
    ("GET", r"/events/(\d+)", "view_event"),
    ("POST", r"/events/(\d+)/door-sales", "door_sale"),
    ("POST", r"/events/(\d+)/orders", "create_order"),
    ("GET", r"/me/tickets", "my_tickets"),
    ("GET", r"/me/orders", "my_orders"),
    ("GET", r"/orders/([0-9a-f]+)", "view_order"),
    ("DELETE", r"/orders/([0-9a-f]+)", "refund_order"),
    ("POST", r"/orders/([0-9a-f]+)/transfer", "transfer_ticket"),
    ("POST", r"/admin/settle-pending", "settle_pending"),
    ("GET", r"/admin/events/(\d+)/sales", "event_sales"),
]


class Api:
    def __init__(self, store, gw=None):
        self.store = store
        self.gw = gw or gateway.Gateway()

    def handle(self, method, path, user=None, body=None, now=None):
        now = int(time.time() * 1000) if now is None else now
        for verb, pattern, name in ROUTES:
            match = re.fullmatch(pattern, path)
            if verb != method or match is None:
                continue
            if user is None and name not in PUBLIC:
                return 401, {"error": "login required"}
            try:
                return getattr(self, name)(user, body or {}, now, *match.groups())
            except Exception:
                log.exception("%s %s failed", method, path)
                raise
        return 404, {"error": "no such route"}

    def _event(self, event_id):
        return self.store.events.get(int(event_id))

    def _public(self, event):
        return {"id": event["id"], "name": event["name"], "price": event["price"], "starts_at": event["starts_at"],
                "seats_left": seats.left(self.store, event["id"])}

    @auth.admin_only
    def create_event(self, user, body, now):
        try:
            event = events.create(self.store, body.get("name"), body.get("capacity"), body.get("price"),
                                  body.get("starts_at"))
        except ValueError as exc:
            return 400, {"error": str(exc)}
        return 201, {"id": event["id"]}

    def list_events(self, user, body, now):
        try:
            after = pages.parse_after(body.get("after"))
            limit = pages.parse_limit(body.get("limit"))
        except ValueError as exc:
            return 400, {"error": str(exc)}
        open_now = [e for e in self.store.all_events() if events.on_sale(e, now) and seats.left(self.store, e["id"]) > 0]
        rows, cursor = pages.page(open_now, key=lambda e: e["id"], after=after, limit=limit)
        return 200, {"events": [self._public(e) for e in rows], "next": cursor}

    def view_event(self, user, body, now, event_id):
        event = self._event(event_id)
        if event is None:
            return 404, {"error": "no such event"}
        return 200, self._public(event)

    @auth.admin_only
    def door_sale(self, user, body, now, event_id):
        event = self._event(event_id)
        if event is None:
            return 404, {"error": "no such event"}
        try:
            tickets = boxoffice.sell(self.store, event["id"], body.get("qty"), body.get("holder"))
        except ValueError as exc:
            return 400, {"error": str(exc)}
        except seats.SoldOut as exc:
            return 409, {"error": f"only {exc} seats left"}
        return 201, {"tickets": [t["id"] for t in tickets]}

    def create_order(self, user, body, now, event_id):
        event = self._event(event_id)
        if event is None:
            return 404, {"error": "no such event"}
        qty = body.get("qty", 1)
        promo = body.get("promo")
        if promo is not None and type(promo) is not str:
            return 400, {"error": "promo is a code"}
        try:
            order = orders.place_order(self.store, self.gw, user["name"], event["id"], qty,
                                       body.get("card"), promo, now)
        except Refused as exc:
            return exc.status, {"error": str(exc)}
        return (201 if order["status"] == "paid" else 202), orders.summary(order)

    def my_tickets(self, user, body, now):
        tickets = self.store.tickets_of(user["name"])
        return 200, {"tickets": [{"id": t["id"], "event_id": t["event_id"], "code": t["code"]} for t in tickets]}

    def my_orders(self, user, body, now):
        try:
            after = pages.parse_after(body.get("after"))
            limit = pages.parse_limit(body.get("limit"))
        except ValueError as exc:
            return 400, {"error": str(exc)}
        rows, cursor = orders.history(self.store, user["name"], after, limit)
        return 200, {"orders": rows, "next": cursor}

    @auth.order_owner
    def view_order(self, user, body, now, order):
        return 200, orders.summary(order, extra=["tickets"])

    @auth.order_owner
    def refund_order(self, user, body, now, order):
        try:
            refunds.refund(self.store, self.gw, order["id"], now)
        except Refused as exc:
            return exc.status, {"error": str(exc)}
        return 200, {"refunded": order["id"]}

    @auth.order_owner
    def transfer_ticket(self, user, body, now, order):
        ticket_id, to = body.get("ticket"), body.get("to")
        if type(ticket_id) is not int or type(to) is not str or to not in self.store.users:
            return 400, {"error": "name a ticket and the account to pass it to"}
        try:
            ticket = transfers.transfer(self.store, ticket_id, to, now)
        except Refused as exc:
            return exc.status, {"error": str(exc)}
        return 200, {"ticket": ticket["id"], "holder": ticket["holder"]}

    @auth.admin_only
    def settle_pending(self, user, body, now):
        orders.expire_pending(self.store, self.gw, now)
        return 200, {"pending": len(self.store.stale_orders(now))}

    @auth.admin_only
    def event_sales(self, user, body, now, event_id):
        event = self._event(event_id)
        if event is None:
            return 404, {"error": "no such event"}
        return 200, orders.sales(self.store, event["id"])
