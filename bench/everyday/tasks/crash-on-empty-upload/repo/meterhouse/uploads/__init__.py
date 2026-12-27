"""Everything that people send us as a file. docs/uploads.md says what each kind takes and in which order a file is checked."""
from meterhouse import auth
from meterhouse.errors import Refused
from meterhouse.uploads import documents, readings, tariffs, tenants
from meterhouse.web import Response

HANDLERS = {
    "readings": readings.take,
    "tenants": tenants.take,
    "tariffs": tariffs.take,
    "documents": documents.take,
}


def upload(app, request, site, kind):
    """One upload, from the token to the entry in the import log."""
    if kind not in HANDLERS:
        raise Refused("unknown_path")
    now = app.clock()
    who = auth.require(app.store, request, "upload", now.date())
    place = app.store.site(site)
    trial = request.flag("check")
    at = now.isoformat(timespec="seconds")
    try:
        if place["closed_on"]:
            raise Refused("site_closed", day=place["closed_on"])
        with app.store.transaction(keep=not trial):
            result = HANDLERS[kind](app.store, place["code"], request, now)
    except Refused as refusal:
        if not trial:
            app.store.log_import(at, place["code"], kind, who["login"], "refused", refusal.code, refusal.line)
        raise
    if not trial:
        app.store.log_import(at, place["code"], kind, who["login"], "accepted", rows=result["rows"])
    return Response(200, result)
