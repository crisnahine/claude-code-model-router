"""Orders over HTTP."""
from shop import clock, orders
from shop.api.http import Response
from shop.errors import BadRequest, Forbidden, NotFound
from shop.people import customer_caller


def visible_order(conn, caller, order_id):
    """The order, if this caller may see it. For a customer, somebody else's order doesn't exist."""
    order = orders.load(conn, order_id)
    if not caller.is_staff and customer_caller(order.customer_id) != caller:
        raise NotFound(f"no order {order_id}")
    return order


def view(order):
    return {
        "id": order.id,
        "status": order.status,
        "currency": order.currency,
        "shipping": order.shipping_paid,
        "total": order.total,
        "placed_at": clock.to_text(order.placed_at),
        "lines": [
            {"line": line.id, "sku": line.sku, "title": line.title, "quantity": line.quantity, "paid": line.paid}
            for line in order.lines
        ],
    }


def get_order(app, request, order_id):
    return Response(200, view(visible_order(app.conn, request.caller, int(order_id))))


def list_orders(app, request):
    """A customer's own orders. Staff name the customer in the query."""
    if request.caller.is_staff:
        customer = request.query.get("customer", "")
        if not customer.isdigit():
            raise BadRequest("name a customer")
        customer_id = int(customer)
    else:
        customer_id = int(request.caller.id.rpartition("-")[2])
    return Response(200, {"orders": [view(order) for order in orders.of_customer(app.conn, customer_id)]})


def cancel_order(app, request, order_id):
    """Calls an order off before dispatch. The nightly job cancels and refunds it."""
    order = visible_order(app.conn, request.caller, int(order_id))
    orders.request_cancel(app.conn, order.id)
    return Response(202, view(orders.load(app.conn, order.id)))


def mark_delivered(app, request, order_id):
    if not request.caller.is_staff:
        raise Forbidden("staff only")
    orders.mark_delivered(app.conn, int(order_id))
    return Response(200, view(orders.load(app.conn, int(order_id))))
