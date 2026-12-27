"""Refunds over HTTP (docs/refunds.md, section 6)."""
from shop import clock, config, gateway
from shop.api.http import Response
from shop.api.orders import visible_order
from shop.errors import BadRequest, Forbidden
from shop.refunds import approval, service, store, webhooks


def view(refund, caller):
    data = {
        "id": refund.id,
        "order": refund.order_id,
        "status": refund.status,
        "amount": refund.amount,
        "shipping": refund.shipping,
        "currency": refund.currency,
        "created_at": clock.to_text(refund.created_at),
        "items": [{"line": p.line_id, "quantity": p.quantity, "amount": p.amount} for p in refund.parts],
    }
    if caller.is_staff:
        data.update(requested_by=refund.requested_by, decided_by=refund.decided_by, reason=refund.reason)
    return data


def _items(data):
    """{line id: units} from the body's list, or None when it has none."""
    if data is None:
        return None
    if not isinstance(data, list) or not data:
        raise BadRequest("items is a list with at least one item")
    items = {}
    for item in data:
        if not isinstance(item, dict) or type(item.get("line")) is not int or type(item.get("quantity")) is not int:
            raise BadRequest("an item has a line and a quantity, both whole numbers")
        if item["line"] in items:
            raise BadRequest(f"line {item['line']} is in the list twice")
        items[item["line"]] = item["quantity"]
    return items


def create_refund(app, request, order_id):
    order = visible_order(app.conn, request.caller, int(order_id))
    body = request.json()
    reason = str(body.get("reason") or "")[:500]
    refund = service.refund_order(
        app.conn, app.gateway, order.id, request.caller, items=_items(body.get("items")), reason=reason
    )
    return Response(201, view(refund, request.caller))


def list_refunds(app, request, order_id):
    order = visible_order(app.conn, request.caller, int(order_id))
    return Response(200, {"refunds": [view(r, request.caller) for r in store.of_order(app.conn, order.id)]})


def get_refund(app, request, refund_id):
    refund = store.load(app.conn, int(refund_id))
    return Response(200, view(refund, request.caller))


def approve_refund(app, request, refund_id):
    refund = approval.approve(app.conn, app.gateway, int(refund_id), request.caller)
    return Response(200, view(refund, request.caller))


def reject_refund(app, request, refund_id):
    refund = approval.reject(app.conn, int(refund_id), request.caller)
    return Response(200, view(refund, request.caller))


def paywick_event(app, request):
    """What Paywick posts to us."""
    if not gateway.verify(request.body, request.headers.get("paywick-signature"), config.PAYWICK_WEBHOOK_SECRET):
        raise Forbidden("wrong signature")
    webhooks.handle(app.conn, request.json())
    return Response(200, {})
