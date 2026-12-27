from shop import ledger, notifications, orders, stock
from shop.errors import BadRequest
from shop.refunds import service, store, webhooks
from tests.support import NELL, ShopCase


def event(refund, status):
    return {"id": f"evt_{refund.id}", "reference": f"refund-{refund.id}", "status": status}


class Succeeded(ShopCase):
    def test_books_it_and_tells_the_customer(self):
        order = self.delivered_order(("MUG-7", 2))
        refund = service.refund_order(self.conn, self.gateway, order.id, NELL)
        webhooks.handle(self.conn, event(refund, "succeeded"))
        self.assertEqual(
            ledger.entries(self.conn, f"refund-{refund.id}"),
            [("sales:refunds", 2500), ("sales:shipping-refunds", 495), ("bank:paywick", -2995)],
        )
        self.assertEqual(orders.load(self.conn, order.id).status, "refunded")
        (_, _, body), = notifications.waiting(self.conn, "ida@brandvold.example")
        self.assertIn("\u20ac29.95", body)

    def test_goods_that_were_sent_back_are_for_the_warehouse(self):
        order = self.delivered_order(("MUG-7", 2))
        refund = service.refund_order(self.conn, self.gateway, order.id, NELL)
        webhooks.handle(self.conn, event(refund, "succeeded"))
        self.assertEqual(stock.level(self.conn, "MUG-7"), 18)

    def test_goods_that_never_left_go_back_into_stock(self):
        order = self.paid_order(("MUG-7", 2))
        orders.request_cancel(self.conn, order.id)
        orders.mark_cancelled(self.conn, order.id)
        refund = service.refund_order(self.conn, self.gateway, order.id, NELL)
        webhooks.handle(self.conn, event(refund, "succeeded"))
        self.assertEqual(stock.level(self.conn, "MUG-7"), 20)

    def test_a_part_leaves_the_order_as_it_is(self):
        order = self.delivered_order(("MUG-7", 2))
        refund = service.refund_order(self.conn, self.gateway, order.id, NELL, {order.lines[0].id: 1})
        webhooks.handle(self.conn, event(refund, "succeeded"))
        self.assertEqual(orders.load(self.conn, order.id).status, "delivered")

    def test_the_same_event_twice(self):
        order = self.delivered_order(("MUG-7", 2))
        refund = service.refund_order(self.conn, self.gateway, order.id, NELL)
        for _ in range(2):
            webhooks.handle(self.conn, event(refund, "succeeded"))
        self.assertEqual(ledger.balance(self.conn, "sales:refunds", "EUR"), 2500)


class Otherwise(ShopCase):
    def test_failed(self):
        order = self.delivered_order(("MUG-7", 2))
        refund = service.refund_order(self.conn, self.gateway, order.id, NELL)
        webhooks.handle(self.conn, event(refund, "pending"))
        self.assertEqual(store.load(self.conn, refund.id).status, "processing")
        webhooks.handle(self.conn, event(refund, "failed"))
        self.assertEqual(store.load(self.conn, refund.id).status, "failed")
        self.assertEqual(ledger.entries(self.conn, f"refund-{refund.id}"), [])

    def test_something_else(self):
        for wrong in ({}, {"reference": "charge-1", "status": "failed"}, {"reference": "refund-1", "status": "lost"}):
            with self.assertRaises(BadRequest):
                webhooks.handle(self.conn, wrong)
