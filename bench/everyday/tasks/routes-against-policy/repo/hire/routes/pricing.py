"""The price list and the discounts on it."""
import re

from hire.access import everyone, permission, requires
from hire.domain.calendar import parse_day
from hire.domain.money import parse, text
from hire.http import BadRequest, Conflict, NotFound, Response
from hire.routing import Group

group = Group("/v1/pricing", default=permission("pricing.write"))

CODE = re.compile(r"[A-Z0-9]{4,12}")


@group.get()
@everyone
def price_list(request):
    prices = {}
    for item in request.store.equipment.find():
        if item["state"] != "retired":
            prices[item["sku"]] = {"sku": item["sku"], "name": item["name"], "day_rate": item["day_rate"]}
    return Response({"currency": request.settings.currency, "vat_rate": str(request.settings.vat_rate),
                     "prices": [prices[sku] for sku in sorted(prices)]})


@group.put("/{sku}")
def set_price(request, sku):
    """The new day rate holds for new bookings. Those we have keep their price."""
    items = request.store.equipment.find(sku=sku)
    if not items:
        raise NotFound("nothing with this number")
    rate = text(parse(request.field("day_rate"), "day_rate"))
    for item in items:
        item["day_rate"] = rate
    request.store.note(request, f"pricing.set {rate}", sku)
    return Response({"sku": sku, "day_rate": rate, "items": len(items)})


@group.get("/discounts")
@requires("pricing.discounts")
def list_discounts(request):
    """Running and past discounts, with the trade codes we agreed with single customers."""
    return Response({"discounts": request.store.discounts.find()})


@group.post("/discounts")
@requires("pricing.write", "pricing.promote")
def add_discount(request):
    code, percent = request.field("code").upper(), request.field("percent", int)
    if not CODE.fullmatch(code):
        raise BadRequest("a code has 4 to 12 letters and digits", field="code")
    if not 1 <= percent <= 40:
        raise BadRequest("a discount is between 1 and 40 percent", field="percent")
    if request.store.discounts.first(code=code):
        raise Conflict("this code exists")
    until = parse_day(request.field("until"), "until")
    discount = request.store.discounts.add(code=code, sku=request.field("sku", required=False, default="*"),
                                           percent=percent, until=until.isoformat())
    request.store.note(request, "pricing.discount", discount["id"])
    return Response(discount, 201)
