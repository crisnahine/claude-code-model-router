from stallbook.http.messages import fields
from stallbook.http.pages import page


def _shape(trader):
    return dict(trader, flagged=bool(trader["flagged"]))


def list_traders(ctx):
    return 200, page([_shape(trader) for trader in ctx.app.traders.all()], ctx.request.query)


def register(ctx):
    name, trade, email = fields(ctx.request.json(), required=("name", "trade", "email"))
    return 201, _shape(ctx.app.traders.register(name, trade, email, ctx.actor))


def set_risk(ctx):
    (score,) = fields(ctx.request.json(), required=("score",))
    return 200, _shape(ctx.app.traders.set_risk(ctx["trader_id"], score, ctx.actor))


def add_routes(router):
    router.add("GET", "/v1/traders", "clerk", list_traders)
    router.add("POST", "/v1/traders", "clerk", register)
    router.add("PUT", "/v1/traders/{trader_id}/risk", "manager", set_risk)
