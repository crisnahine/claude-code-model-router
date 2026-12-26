from shop.errors import BadRequest, Conflict, Forbidden, NothingToRefund
from shop.refunds import approval, service, store
from tests.support import NELL, ODO, ShopCase


class Items(ShopCase):
    def test_some_units_of_one_line(self):
        order = self.delivered_order(("MUG-7", 4), ("KETTLE-1", 1))
        mugs, _ = order.lines
        refund = service.refund_order(self.conn, self.gateway, order.id, NELL, {mugs.id: 2})
        self.assertEqual((refund.amount, refund.shipping), (2500, 0))
        self.assertEqual([(part.line_id, part.quantity) for part in refund.parts], [(mugs.id, 2)])

    def test_the_last_units_bring_the_shipping_charge(self):
        order = self.delivered_order(("MUG-7", 2), ("KETTLE-1", 1))
        mugs, kettle = order.lines
        service.refund_order(self.conn, self.gateway, order.id, NELL, {mugs.id: 1})
        refund = service.refund_order(self.conn, self.gateway, order.id, NELL)
        self.assertEqual((refund.amount, refund.shipping), (1250 + 3400 + 495, 495))

    def test_more_units_than_are_left(self):
        order = self.delivered_order(("MUG-7", 3))
        line = order.lines[0].id
        service.refund_order(self.conn, self.gateway, order.id, NELL, {line: 2})
        with self.assertRaises(NothingToRefund):
            service.refund_order(self.conn, self.gateway, order.id, NELL, {line: 2})

    def test_a_line_of_another_order(self):
        order, other = self.delivered_order(("MUG-7", 1)), self.delivered_order(("MUG-7", 1))
        with self.assertRaises(BadRequest):
            service.refund_order(self.conn, self.gateway, order.id, NELL, {other.lines[0].id: 1})


class Approval(ShopCase):
    def setUp(self):
        super().setUp()
        self.order = self.delivered_order(("LAMP-3", 3))
        self.refund = service.refund_order(self.conn, self.gateway, self.order.id, NELL)

    def test_a_large_refund_waits(self):
        self.assertEqual((self.refund.status, self.refund.amount), ("awaiting_approval", 26700))
        self.assertEqual(self.gateway.calls, [])

    def test_approved(self):
        refund = approval.approve(self.conn, self.gateway, self.refund.id, ODO)
        self.assertEqual((refund.status, refund.decided_by), ("processing", "staff-odo"))
        self.assertEqual(len(self.gateway.calls), 1)
        with self.assertRaises(Conflict):
            approval.approve(self.conn, self.gateway, self.refund.id, ODO)

    def test_rejected(self):
        self.assertEqual(approval.reject(self.conn, self.refund.id, ODO).status, store.REJECTED)
        again = service.refund_order(self.conn, self.gateway, self.order.id, NELL, {self.order.lines[0].id: 1})
        self.assertEqual(again.status, "processing")

    def test_not_by_staff_and_not_by_who_asked(self):
        with self.assertRaises(Forbidden):
            approval.approve(self.conn, self.gateway, self.refund.id, NELL)
        own = service.refund_order(self.conn, self.gateway, self.delivered_order(("LAMP-3", 4)).id, ODO)
        with self.assertRaises(Forbidden):
            approval.approve(self.conn, self.gateway, own.id, ODO)
