"""Depots: where they are, when they are open and who works there."""
from hire.access import EVERYONE, requires
from hire.domain.calendar import parse_day
from hire.http import BadRequest, NotFound, Response
from hire.routing import Group

group = Group("/v1/depots", default=EVERYONE)

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def load(request, depot_id):
    depot = request.store.depots.get(depot_id)
    if depot is None:
        raise NotFound("no such depot")
    return depot


def week_of(request):
    asked = request.query.get("week")
    if asked:
        return asked
    year, week, _ = request.store.today().isocalendar()
    return f"{year}-W{week:02}"


@group.get()
def list_depots(request):
    return Response({"depots": request.store.depots.find()})


@group.patch("/{depot_id}")
@requires("depots.write")
def change_depot(request, depot_id):
    depot = load(request, depot_id)
    changes = {f: request.field(f) for f in ("name", "address", "hours") if f in request.body}
    if "open" in request.body:
        changes["open"] = request.field("open", bool)
    if not changes:
        raise BadRequest("nothing to change")
    depot.update(changes)
    request.store.note(request, "depot.change", depot_id)
    return Response(depot)


@group.get("/{depot_id}/rota")
def show_rota(request, depot_id):
    """Who works when, for the week in `week` (2025-W41) or the current one."""
    load(request, depot_id)
    week = week_of(request)
    rota = request.store.rotas.first(depot_id=depot_id, week=week)
    return Response({"depot_id": depot_id, "week": week, "shifts": rota["shifts"] if rota else []})


@group.put("/{depot_id}/rota")
@requires("depots.rota")
def write_rota(request, depot_id):
    load(request, depot_id)
    monday = parse_day(request.field("from"), "from")
    if monday.weekday() != 0:
        raise BadRequest("a rota starts on a Monday", field="from")
    shifts = request.field("shifts", list)
    for shift in shifts:
        if not isinstance(shift, dict) or shift.get("day") not in DAYS or not shift.get("who"):
            raise BadRequest("each shift needs a day and a name", field="shifts")
    year, week, _ = monday.isocalendar()
    key = f"{year}-W{week:02}"
    rota = request.store.rotas.first(depot_id=depot_id, week=key) or request.store.rotas.add(depot_id=depot_id, week=key)
    rota["shifts"] = shifts
    request.store.note(request, "depot.rota", rota["id"])
    return Response(rota)
