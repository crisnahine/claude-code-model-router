"""The addresses that only look. Each takes the application, the request and the parts of the path."""
from meterhouse import amounts, auth, billing, consumption
from meterhouse.errors import Refused
from meterhouse.periods import Month
from meterhouse.web import Response


def _site(app, request, site, right="view"):
    auth.require(app.store, request, right, app.clock().date())
    return app.store.site(site)


def _month(app, request):
    """The month in the query, or the one before today."""
    text = request.query.get("month", "")
    if not text:
        return Month.of(app.clock().date()).before()
    try:
        return Month.parse(text)
    except ValueError as problem:
        raise Refused("bad_query", problem=f"{problem}.") from None


def sites(app, request):
    auth.require(app.store, request, "view", app.clock().date())
    return Response(200, {"sites": app.store.sites()})


def tenants(app, request, site):
    place = _site(app, request, site)
    keys = ("unit", "name", "email", "moved_in")
    return Response(200, {"tenants": [{key: tenant[key] for key in keys} for tenant in app.store.tenants(place["code"])]})


def readings(app, request, site):
    place = _site(app, request, site)
    month = _month(app, request)
    found = app.store.readings_in(place["code"], month.first.isoformat(), month.last.isoformat())
    return Response(200, {
        "month": str(month),
        "readings": [
            {"meter": r["meter"], "unit": r["unit"], "kind": r["kind"], "read_on": r["read_on"], "value": amounts.show(r["value"], 3)}
            for r in found
        ],
        "missing": [meter["number"] for meter in consumption.missing(app.store, place["code"], month)],
    })


def tariffs(app, request, site):
    place = _site(app, request, site)
    return Response(200, {"tariffs": [
        {
            "kind": t["kind"],
            "valid_from": t["valid_from"],
            "unit_price": amounts.show(t["unit_price"], 4),
            "monthly_fee": amounts.show(t["monthly_fee"], 2),
        }
        for t in app.store.tariffs(place["code"])
    ]})


def imports(app, request, site):
    place = _site(app, request, site)
    text = request.query.get("limit", "50")
    if not text.isdigit() or not 1 <= int(text) <= 500:
        raise Refused("bad_query", problem="limit is a number from 1 to 500.")
    keys = ("at", "kind", "login", "outcome", "code", "line", "rows")
    return Response(200, {"imports": [{key: entry[key] for key in keys} for entry in app.store.imports(place["code"], int(text))]})


def documents(app, request, site):
    place = _site(app, request, site)
    return Response(200, {"documents": app.store.documents(place["code"])})


def document(app, request, site, document):
    place = _site(app, request, site)
    found = app.store.document(place["code"], int(document)) if document.isdigit() else None
    if found is None:
        raise Refused("unknown_document", id=document)
    return Response(200, found["content"], found["type"])


def bills(app, request, site):
    place = _site(app, request, site, "bill")
    month = _month(app, request)
    return Response(200, {"month": str(month), "bills": [
        {
            "unit": made["unit"],
            "tenant": made["tenant"],
            "total": amounts.show(made["total"], 2),
            "complete": made["complete"],
        }
        for made in billing.bills(app.store, place["code"], month)
    ]})


def statement(app, request, site, unit):
    place = _site(app, request, site, "bill")
    made = billing.bill(app.store, place["code"], unit, _month(app, request))
    if made is None:
        raise Refused("bad_query", problem=f"Nobody had unit {unit} at the end of that month.")
    return Response(200, billing.statement(made, place), "text/plain")
