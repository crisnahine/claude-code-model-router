"""Reports for the back office."""
import re

from hire.access import permission, requires, signed_in
from hire.domain import figures
from hire.http import BadRequest, NotFound, Response
from hire.routing import Group

group = Group("/v1/reports", default=permission("reports.revenue"))

MONTH = re.compile(r"20\d\d-(0[1-9]|1[0-2])")
SUBJECTS = ("bookings", "invoices", "payments")


def month_of(request):
    month = request.query.get("month") or request.store.today().isoformat()[:7]
    if not MONTH.fullmatch(month):
        raise BadRequest("give the month as 2025-10", field="month")
    return month


@group.get("/utilisation")
def utilisation(request):
    """How much of its time the equipment of each depot was out."""
    month = month_of(request)
    return Response({"month": month, "depots": figures.utilisation(
        request.store.equipment.find(), request.store.bookings.find(), month)})


@group.get("/revenue")
def revenue(request):
    return Response(figures.revenue(request.store.invoices.find(), month_of(request)))


@group.get("/depots/{depot_id}")
@signed_in
def depot_report(request, depot_id):
    """The day sheet of a depot: what goes out and what comes back."""
    if request.store.depots.get(depot_id) is None:
        raise NotFound("no such depot")
    day = request.query.get("day") or request.store.today().isoformat()
    items = {i["id"]: i["name"] for i in request.store.equipment.find(depot_id=depot_id)}
    mine = [b for b in request.store.bookings.find() if b["item_id"] in items]
    return Response({"depot_id": depot_id, "day": day,
                     "going_out": [{"booking": b["id"], "item": items[b["item_id"]]} for b in mine
                                   if b["start"] == day and b["status"] == "reserved"],
                     "coming_back": [{"booking": b["id"], "item": items[b["item_id"]]} for b in mine
                                     if b["end"] == day and b["status"] == "out"]})


@group.post("/exports")
@requires("reports.export")
def start_export(request):
    """Collects the rows of one subject and one month for a file."""
    subject, month = request.field("subject"), request.field("month")
    if subject not in SUBJECTS:
        raise BadRequest(f"subject is one of {', '.join(SUBJECTS)}", field="subject")
    if not MONTH.fullmatch(month):
        raise BadRequest("give the month as 2025-10", field="month")
    day_field = {"bookings": "start", "invoices": "issued", "payments": "at"}[subject]
    rows = [r for r in getattr(request.store, subject).find() if r[day_field].startswith(month)]
    export = request.store.exports.add(subject=subject, month=month, rows=rows, by=request.caller.label(),
                                       at=request.store.now().isoformat())
    request.store.note(request, "report.export", export["id"])
    return Response({"id": export["id"], "rows": len(rows)}, 201)


@group.get("/exports/{export_id}")
def show_export(request, export_id):
    export = request.store.exports.get(export_id)
    if export is None:
        raise NotFound("no such export")
    return Response(export)
