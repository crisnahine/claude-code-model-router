"""Routes for the machines that watch the service."""
import hire
from hire.access import everyone, permission
from hire.http import Response
from hire.routing import Group

group = Group("", default=permission("system.read"))


@group.get("/health")
@everyone
def health(request):
    return Response({"status": "read-only" if request.settings.read_only else "ok"})


@group.get("/metrics")
def metrics(request):
    store = request.store
    states = {}
    for booking in store.bookings.find():
        states[booking["status"]] = states.get(booking["status"], 0) + 1
    return Response({"version": hire.__version__, "environment": request.settings.environment, "bookings": states,
                     "open_sessions": len(store.sessions), "items": len(store.equipment)})
