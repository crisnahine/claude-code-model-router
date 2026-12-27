from shop import audit, notifications, orders
from shop.errors import NothingToRefund, NotRefundable
from shop.refunds import service, store
from tests.support import NELL, FakeGateway, ShopCase


class WholeOrders(ShopCase):
    def test_gives_back_the_goods_and_the_shipping(self):
        order = self.delivered_order(("MUG-7", 2), ("KETTLE-1", 1))
        refund = service.refund_order(self.conn, self.gateway, order.id, NELL, reason="arrived broken")
        self.assertEqual((refund.status, refund.amount, refund.shipping), ("processing", 6395, 495))
        self.assertEqual(
            self.gateway.calls,
            [{"charge": f"ch_{order.id}", "amount": 6395, "currency": "EUR", "reference": f"refund-{refund.id}"}],
        )
        self.assertEqual([line[1:] for line in audit.of(self.conn, f"refund-{refund.id}")],
                         [("staff-nell", "refund.requested", "arrived broken")])

    def test_once(self):
        order = self.delivered_order(("MUG-7", 2))
        service.refund_order(self.conn, self.gateway, order.id, NELL)
        with self.assertRaises(NothingToRefund):
            service.refund_order(self.conn, self.gateway, order.id, NELL)

    def test_again_after_a_refund_that_was_declined(self):
        order = self.delivered_order(("MUG-7", 2))
        first = service.refund_order(self.conn, FakeGateway("declined"), order.id, NELL)
        self.assertEqual(first.status, "failed")
        self.assertEqual(len(notifications.waiting(self.conn, "orders@larkmoor.example")), 1)
        second = service.refund_order(self.conn, self.gateway, order.id, NELL)
        self.assertEqual((second.status, second.amount), ("processing", first.amount))


class Window(ShopCase):
    def test_thirty_days_after_delivery(self):
        order = self.delivered_order(("MUG-7", 1))
        self.pass_time(days=30)
        service.refund_order(self.conn, self.gateway, order.id, NELL)
        late = self.delivered_order(("MUG-7", 1))
        self.pass_time(days=31)
        with self.assertRaises(NotRefundable):
            service.refund_order(self.conn, self.gateway, late.id, NELL)

    def test_not_before_it_has_arrived(self):
        order = self.paid_order(("MUG-7", 1))
        orders.mark_dispatched(self.conn, order.id)
        with self.assertRaises(NotRefundable):
            service.refund_order(self.conn, self.gateway, order.id, NELL)


class Sending(ShopCase):
    def test_a_provider_that_never_answers(self):
        gateway = FakeGateway("timeout", "timeout", "timeout")
        refund = service.refund_order(self.conn, gateway, self.delivered_order(("MUG-7", 1)).id, NELL)
        self.assertEqual((refund.status, len(gateway.calls)), ("processing", 3))

    def test_a_provider_that_answers_late(self):
        gateway = FakeGateway("timeout", "taken")
        refund = service.refund_order(self.conn, gateway, self.delivered_order(("MUG-7", 1)).id, NELL)
        self.assertEqual((refund.status, len(gateway.calls)), (store.PROCESSING, 2))
