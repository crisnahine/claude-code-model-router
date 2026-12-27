"""Bookings, for the kiosks and the office."""
from lanebook import bookings
from lanebook.errors import ApiError
from lanebook.http.messages import json_response

WHO = ("kiosk", "office")


def add_routes(router):
    router.add("POST", "/bookings", create, WHO)
    router.add("GET", "/bookings/{booking}", read, WHO)
    router.add("DELETE", "/bookings/{booking}", cancel, WHO)


def number(text):
    if not (text.isascii() and text.isdigit()):
        raise ApiError("not_found", f"there is no booking {text}")
    return int(text)


def create(app, request):
    slot, lane, name, born = request.fields(slot=str, lane=str, name=str, born=int)
    return json_response(201, bookings.book(app.store, app.clock(), slot, lane, name, born))


def read(app, request, booking):
    return json_response(200, bookings.get(app.store, number(booking)))


def cancel(app, request, booking):
    return json_response(200, bookings.cancel(app.store, app.clock(), number(booking)))
