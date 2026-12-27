from lido.errors import PaymentError
from lido.money import text
from lido.routes import customer_of, field
from lido.services import orders
from lido.web.router import created, ok, route


@route("POST", "/v1/orders")
def create(app, request):
    order = orders.create(app, customer_of(request), field(request, "lines", list))
    return created("order.created", **_view(app, request, order))


@route("GET", "/v1/orders/{order_id}")
def show(app, request, order_id):
    return ok("order.found", **_view(app, request, orders.find(app, order_id, customer_of(request))))


@route("POST", "/v1/orders/{order_id}/pay", errors={PaymentError: (402, "order.not_paid")})
def pay(app, request, order_id):
    order = orders.pay(app, order_id, customer_of(request), field(request, "card_token"))
    return ok("order.paid", **_view(app, request, order))


def _view(app, request, order) -> dict:
    return {"id": order["id"], "status": order["status"], "lines": order["lines"], "total": order["total"],
            "total_text": text(order["total"], app.settings["shop"]["currency"], request.language)}
