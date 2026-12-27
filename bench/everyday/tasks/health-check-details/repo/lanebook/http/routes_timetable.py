"""Pools and slots. Everybody can read them."""
from lanebook import timetable
from lanebook.errors import ApiError
from lanebook.http.messages import json_response


def add_routes(router):
    router.add("GET", "/pools", list_pools)
    router.add("GET", "/pools/{pool}/slots", list_slots)


def list_pools(app, request):
    return json_response(200, {"pools": [
        {"id": name, "name": pool["name"], "length_m": pool["length_m"], "lanes": pool["lanes"]} for name, pool in timetable.pools().items()]})


def list_slots(app, request, pool):
    if "day" not in request.query:
        raise ApiError("bad_request", "day is missing")
    day = timetable.parse_day(request.query["day"])
    return json_response(200, {"pool": pool, "day": day.isoformat(), "slots": timetable.day(app.store, pool, day)})
