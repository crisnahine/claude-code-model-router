from stallbook import money
from stallbook.http.messages import fields
from stallbook.http.pages import page


def _shape(booking):
    return dict(booking, price=money.as_json(booking["price"]))


def list_bookings(ctx):
    query = ctx.request.query
    found = ctx.app.bookings.find(query.get("market_id"), query.get("day"), query.get("trader_id"), query.get("status"))
    return 200, page([_shape(booking) for booking in found], query)


def get_booking(ctx):
    return 200, _shape(ctx.app.bookings.get(ctx["booking_id"]))


def hold(ctx):
    market_id, pitch, day, trader_id, source = fields(
        ctx.request.json(), required=("market_id", "pitch", "day", "trader_id"), optional=("source",))
    return 201, _shape(ctx.app.bookings.hold(market_id, pitch, day, trader_id, source or "web", ctx.actor))


def confirm(ctx):
    fields(ctx.request.json())
    return 200, _shape(ctx.app.bookings.confirm(ctx["booking_id"], ctx.actor))


def move(ctx):
    pitch, day = fields(ctx.request.json(), optional=("pitch", "day"))
    return 200, _shape(ctx.app.bookings.move(ctx["booking_id"], pitch, day, ctx.actor))


def cancel(ctx):
    reason, note = fields(ctx.request.json(), required=("reason",), optional=("note",))
    return 200, _shape(ctx.app.bookings.cancel(ctx["booking_id"], reason, ctx.actor, note or ""))


def add_routes(router):
    router.add("GET", "/v1/bookings", "viewer", list_bookings)
    router.add("POST", "/v1/bookings", "clerk", hold)
    router.add("GET", "/v1/bookings/{booking_id}", "viewer", get_booking)
    router.add("POST", "/v1/bookings/{booking_id}/confirm", "clerk", confirm)
    router.add("POST", "/v1/bookings/{booking_id}/move", "clerk", move)
    router.add("POST", "/v1/bookings/{booking_id}/cancel", "clerk", cancel)
