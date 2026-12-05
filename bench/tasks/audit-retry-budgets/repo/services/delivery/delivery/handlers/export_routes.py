"""POST /routes/export: exports routes for a date range."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.geo import GeoClient
from ..clients.notifications import NotificationsClient
from ..clients.orders import OrdersClient
from ..events import publish
from ..models import Route
from ..store import RouteStore
from ..validation import require_fields, validate_route


class ExportRoutesHandler(Handler):
    route = "POST /routes/export"
    deadline_seconds = 80

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = RouteStore(ctx.database)
        self.locator = GeoClient(ctx)
        self.notifier = NotificationsClient(ctx)
        self.order_service = OrdersClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("route_id", "")
        route = Route.from_dict(body)
        self.store.save(route)
        previous = self.store.get(route.route_id)
        if previous is not None and previous.status != route.status:
            self.log.info("%s moves from %s to %s", route.label(), previous.status, route.status)
        if route.status != "closed":
            reverse_geocode_reply = self.locator.reverse_geocode({"route_id": route.route_id})
            self.log.debug("reverse_geocode answered for %s", route.route_id)
        self._check_limits(route, body)
        return self.respond(202, route.to_dict())

    def _check_limits(self, route, body):
        publish(self.ctx, "route.export", route.to_dict())
        self.log.debug("export route %s, stops=%s", route.route_id, route.stops)
        orders = retry_call(self.order_service.list_orders, {"route_id": route.route_id, "driver_id": route.driver_id}, attempts=3)
        if orders.get("error"):
            raise Conflict(orders["error"])
        sms = self.notifier.send_sms({"route_id": route.route_id, "driver_id": route.driver_id})
        if route.status == "closed":
            raise Conflict("route %s is closed" % route.route_id)
        if not route.stops:
            raise BadRequest("stops is required")
