"""The equipment we hire out, item by item."""
from hire.access import permission, requires
from hire.domain.money import parse, text
from hire.http import BadRequest, Conflict, NotFound, Response
from hire.routing import Group

group = Group("/v1/equipment", default=permission("equipment.read"))

PUBLIC_FIELDS = ("id", "sku", "name", "day_rate", "depot_id")


def load(request, item_id):
    item = request.store.equipment.get(item_id)
    if item is None:
        raise NotFound("no such item")
    return item


@group.get()
def list_equipment(request):
    """The catalogue. `q` searches in the names, and `depot_id` shows one depot."""
    query = request.query
    items = [i for i in request.store.equipment.find() if i["state"] != "retired"]
    if query.get("depot_id"):
        items = [i for i in items if i["depot_id"] == query["depot_id"]]
    if query.get("q"):
        items = [i for i in items if query["q"].lower() in i["name"].lower()]
    return Response({"items": [{f: i[f] for f in PUBLIC_FIELDS} for i in items]})


@group.get("/{item_id}")
def show_item(request, item_id):
    item = load(request, item_id)
    held = [{"start": b["start"], "end": b["end"]} for b in request.store.bookings.find(item_id=item_id)
            if b["status"] in ("reserved", "out")]
    return Response({**{f: item[f] for f in PUBLIC_FIELDS}, "taken": held})


@group.post()
@requires("equipment.write")
def add_item(request):
    depot_id = request.field("depot_id")
    if request.store.depots.get(depot_id) is None:
        raise BadRequest("no such depot", field="depot_id")
    item = request.store.equipment.add(sku=request.field("sku").upper(), name=request.field("name"),
                                       day_rate=text(parse(request.field("day_rate"), "day_rate")),
                                       value=text(parse(request.field("value"), "value")), depot_id=depot_id,
                                       state="ready")
    request.store.note(request, "equipment.add", item["id"])
    return Response(item, 201)


@group.delete("/{item_id}")
@requires("equipment.retire")
def retire_item(request, item_id):
    """The item leaves the catalogue for good. Its history stays."""
    item = load(request, item_id)
    if any(b["status"] in ("reserved", "out") for b in request.store.bookings.find(item_id=item_id)):
        raise Conflict("the item still has bookings")
    item["state"] = "retired"
    request.store.note(request, "equipment.retire", item_id)
    return Response(status=204)


@group.get("/{item_id}/history")
def item_history(request, item_id):
    item = load(request, item_id)
    return Response({"item": item, "bookings": request.store.bookings.find(item_id=item_id),
                     "faults": request.store.faults.find(item_id=item_id)})


@group.post("/{item_id}/faults")
@requires("equipment.faults")
def report_fault(request, item_id):
    item = load(request, item_id)
    fault = request.store.faults.add(item_id=item_id, by=request.caller.label(), at=request.store.now().isoformat(),
                                     text=request.field("text"),
                                     unsafe=request.field("unsafe", bool, required=False, default=False))
    if fault["unsafe"] and item["state"] == "ready":
        item["state"] = "repair"
    return Response({"id": fault["id"], "state": item["state"]}, 201)
