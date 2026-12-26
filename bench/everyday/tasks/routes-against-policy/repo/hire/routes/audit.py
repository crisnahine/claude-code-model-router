"""The audit log: one line for every change."""
import datetime as dt

from hire.access import only, permission
from hire.http import BadRequest, Response
from hire.routing import Group

group = Group("/v1/audit", default=permission("audit.read"))

KEEP_DAYS = 730


@group.get()
def list_entries(request):
    """Filters: by, target, since. Newest first, 200 at most."""
    query = request.query
    entries = request.store.audit.find(**{f: query[f] for f in ("by", "target") if query.get(f)})
    if query.get("since"):
        entries = [e for e in entries if e["at"] >= query["since"]]
    return Response({"entries": sorted(entries, key=lambda e: e["at"], reverse=True)[:200]})


@group.post("/purge")
@only("service")
def purge(request):
    """The nightly job takes out what is older than two years."""
    days = request.field("older_than_days", int, required=False, default=KEEP_DAYS)
    if days < KEEP_DAYS:
        raise BadRequest(f"entries stay for at least {KEEP_DAYS} days", field="older_than_days")
    limit = (request.store.now() - dt.timedelta(days=days)).isoformat()
    old = [e["id"] for e in request.store.audit.find() if e["at"] < limit]
    for entry_id in old:
        request.store.audit.remove(entry_id)
    return Response({"purged": len(old)})
