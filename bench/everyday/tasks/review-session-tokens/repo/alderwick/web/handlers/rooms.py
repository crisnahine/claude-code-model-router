"""Rooms and what is booked in them."""
import datetime as dt

from alderwick import bookings, clock, opening_hours, rooms
from alderwick.errors import BadRequest
from alderwick.web.http import Response
from alderwick.web.routing import MEMBER, route


@route("GET", "/rooms", MEMBER)
def every_room(app, request):
    return Response(200, {"rooms": [
        {"id": room.id, "house": room.house, "name": room.name, "seats": room.seats, "credits": room.half_credits / 2}
        for room in rooms.every(app.conn)
    ]})


@route("GET", "/rooms/{id}/day/{day}", MEMBER)
def room_on_day(app, request, room_id, day):
    """Which times are taken. By whom is for managers."""
    try:
        date = dt.date.fromisoformat(day)
    except ValueError:
        raise BadRequest(f"no such day: {day}") from None
    room = rooms.load(app.conn, int(room_id))
    hours = opening_hours.hours_of(date)
    taken = []
    for booking in bookings.on_day(app.conn, room.id, date):
        entry = {"starts_at": clock.text(booking.starts_at), "ends_at": clock.text(booking.ends_at)}
        if request.member.is_manager:
            entry["member"] = booking.member_id
        taken.append(entry)
    opened = [time.strftime("%H:%M") for time in hours] if hours else None
    return Response(200, {"room": room.id, "open": opened, "taken": taken})
