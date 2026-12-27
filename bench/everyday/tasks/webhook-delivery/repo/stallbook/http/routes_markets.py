from stallbook.http.messages import fields
from stallbook.http.pages import page


def _shape(app, market):
    pitches = [dict(pitch, power=bool(pitch["power"]), corner=bool(pitch["corner"]))
               for pitch in app.markets.pitches(market["id"])]
    return dict(market, pitches=pitches)


def list_markets(ctx):
    return 200, page([_shape(ctx.app, market) for market in ctx.app.markets.all()], ctx.request.query)


def create_market(ctx):
    name, town, weekday, opens, closes, pitches = fields(
        ctx.request.json(), required=("name", "town", "weekday", "opens", "closes", "pitches"))
    return 201, _shape(ctx.app, ctx.app.markets.create(name, town, weekday, opens, closes, pitches))


def close_day(ctx):
    day, reason = fields(ctx.request.json(), required=("day", "reason"))
    ctx.app.markets.close_day(ctx["market_id"], day, reason, ctx.actor)
    return 200, {"market_id": ctx["market_id"], "day": day, "reason": reason}


def add_routes(router):
    router.add("GET", "/v1/markets", "viewer", list_markets)
    router.add("POST", "/v1/markets", "manager", create_market)
    router.add("POST", "/v1/markets/{market_id}/closures", "manager", close_day)
