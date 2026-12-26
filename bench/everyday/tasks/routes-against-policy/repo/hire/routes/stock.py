"""Things we sell over the counter: blades, gloves, sand, fuel. Counted by depot."""
from hire.access import only, permission, requires
from hire.http import BadRequest, Conflict, NotFound, Response
from hire.routing import Group

group = Group("/v1/stock", default=permission("stock.read"))


def level(request, depot_id, sku):
    return request.store.stock.first(depot_id=depot_id, sku=sku)


@group.get()
def list_stock(request):
    totals = {}
    for row in request.store.stock.find():
        totals.setdefault(row["sku"], {})[row["depot_id"]] = row["count"]
    return Response({"stock": [{"sku": sku, "depots": depots, "total": sum(depots.values())}
                               for sku, depots in sorted(totals.items())]})


@group.get("/{depot_id}")
def depot_stock(request, depot_id):
    if request.store.depots.get(depot_id) is None:
        raise NotFound("no such depot")
    return Response({"stock": {r["sku"]: r["count"] for r in request.store.stock.find(depot_id=depot_id)}})


@group.put("/{depot_id}/{sku}")
@requires("stock.correct")
def correct_count(request, depot_id, sku):
    """After a count by hand. The reason goes in the audit log."""
    row = level(request, depot_id, sku)
    if row is None:
        raise NotFound("this depot doesn't stock that")
    count = request.field("count", int)
    if count < 0:
        raise BadRequest("a count can't be negative", field="count")
    request.store.note(request, f"stock.correct {row['count']} -> {count}: {request.field('reason')}", row["id"])
    row["count"] = count
    return Response(row)


@group.post("/transfers")
@requires("stock.move")
def transfer(request):
    """Moves stock from one depot to another and books it on both sides at once."""
    sku, count = request.field("sku"), request.field("count", int)
    source, target = request.field("from"), request.field("to")
    if source == target or request.store.depots.get(target) is None:
        raise BadRequest("choose two different depots", field="to")
    row = level(request, source, sku)
    if count < 1 or row is None or row["count"] < count:
        raise Conflict("there isn't that much in stock")
    row["count"] -= count
    other = level(request, target, sku) or request.store.stock.add(depot_id=target, sku=sku, count=0)
    other["count"] += count
    move = request.store.transfers.add(sku=sku, count=count, source=source, target=target, by=request.caller.label(),
                                       at=request.store.now().isoformat())
    request.store.note(request, "stock.transfer", move["id"])
    return Response(move, 201)


@group.post("/sync")
@only("service")
def sync(request):
    """The tills send what they sold since the last call."""
    sold = request.field("sold", list)
    missing = []
    for line in sold:
        row = level(request, line.get("depot_id"), line.get("sku")) if isinstance(line, dict) else None
        if row is None or not isinstance(line.get("count"), int):
            missing.append(line)
            continue
        row["count"] = max(0, row["count"] - line["count"])
    return Response({"booked": len(sold) - len(missing), "unknown": missing})
