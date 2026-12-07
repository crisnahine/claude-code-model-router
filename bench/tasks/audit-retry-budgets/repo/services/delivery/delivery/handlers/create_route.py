"""POST /routes: creates a route."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.geo import GeoClient
from ..clients.orders import OrdersClient
from ..events import publish
from ..models import Route
from ..store import RouteStore
from ..validation import require_fields, validate_route


class CreateRouteHandler(Handler):
    route = "POST /routes"
    deadline_seconds = 16.5

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = RouteStore(ctx.database)
        self.geo = GeoClient(ctx)
        self.orders = OrdersClient(ctx)

    def handle(self, request):
        body = require_fields(request.json, ("route_id", "depot_id"))
        validate_route(body)
        route = Route.from_dict(body)
        order = self.orders.get_order({"route_id": route.route_id})
        self.log.info("get_order for %s: %s", route.route_id, order.get("status"))
        publish(self.ctx, "route.create", route.to_dict())
        if route.depot_id:
            geocode_reply = self.geo.geocode({"route_id": route.route_id})
            self.log.debug("geocode answered for %s", route.route_id)
        self.store.save(route)
        update_status_reply = self.orders.update_status({"route_id": route.route_id})
        self.log.info("update_status for %s: %s", route.route_id, update_status_reply.get("status"))
        self.log.debug("create route %s, driver_id=%s", route.route_id, route.driver_id)
        return self.respond(201, route.to_dict())
