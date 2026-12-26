"""A member's bookings."""
from alderwick import bookings, clock
from alderwick.errors import BadRequest
from alderwick.web.http import Response
from alderwick.web.routing import MEMBER, route


def _view(booking):
    return {
        "id": booking.id,
        "room": booking.room_id,
        "starts_at": clock.text(booking.starts_at),
        "ends_at": clock.text(booking.ends_at),
        "cancelled": booking.cancelled,
    }


def _moment(request, name):
    try:
        return clock.parse(request.text(name))
    except ValueError:
        raise BadRequest(f"{name} isn't a time such as 2026-11-03T10:15:00Z") from None


@route("GET", "/bookings", MEMBER)
def to_come(app, request):
    return Response(200, {"bookings": [_view(b) for b in bookings.to_come(app.conn, request.member.id)]})


@route("POST", "/bookings", MEMBER)
def book(app, request):
    room = request.data().get("room")
    if type(room) is not int:
        raise BadRequest("room is the number of a room")
    booking = bookings.book(app.conn, request.member, room, _moment(request, "starts_at"), _moment(request, "ends_at"))
    return Response(201, _view(booking))


@route("DELETE", "/bookings/{id}", MEMBER)
def cancel(app, request, booking_id):
    return Response(200, _view(bookings.cancel(app.conn, request.member, int(booking_id))))
