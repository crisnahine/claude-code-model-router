"""Passes: the office sells them, the turnstiles take visits off them."""
from lanebook import passes
from lanebook.errors import ApiError
from lanebook.http.messages import json_response


def add_routes(router):
    router.add("POST", "/passes", sell, ("office",))
    router.add("GET", "/passes/{card}", read, ("office", "turnstile"))
    router.add("POST", "/passes/{card}/visits", visit, ("turnstile",))


def number(text):
    if not (text.isascii() and text.isdigit()):
        raise ApiError("not_found", f"there is no pass {text}")
    return int(text)


def sell(app, request):
    name, born = request.fields(name=str, born=int)
    return json_response(201, passes.sell(app.store, app.clock(), name, born))


def read(app, request, card):
    return json_response(200, passes.get(app.store, number(card)))


def visit(app, request, card):
    return json_response(201, passes.check_in(app.store, app.clock(), number(card)))
