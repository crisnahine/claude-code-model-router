from stallbook.http.messages import fields
from stallbook.http.pages import page


def _shape(endpoint, secret=False):
    """An endpoint without its secrets. The answers to creating one and to changing its secret show the new one."""
    shown = {name: value for name, value in endpoint.items() if name not in ("secret", "previous_secret")}
    return dict(shown, secret=endpoint["secret"]) if secret else shown


def list_endpoints(ctx):
    return 200, page([_shape(endpoint) for endpoint in ctx.app.endpoints.all()], ctx.request.query)


def create_endpoint(ctx):
    url, events, description = fields(ctx.request.json(), required=("url", "events"), optional=("description",))
    return 201, _shape(ctx.app.endpoints.create(url, events, description or ""), secret=True)


def get_endpoint(ctx):
    return 200, _shape(ctx.app.endpoints.get(ctx["endpoint_id"]))


def update_endpoint(ctx):
    url, events, description = fields(ctx.request.json(), optional=("url", "events", "description"))
    return 200, _shape(ctx.app.endpoints.update(ctx["endpoint_id"], url, events, description))


def delete_endpoint(ctx):
    ctx.app.endpoints.delete(ctx["endpoint_id"])
    return 200, {}


def rotate_secret(ctx):
    fields(ctx.request.json())
    return 200, _shape(ctx.app.endpoints.rotate_secret(ctx["endpoint_id"]), secret=True)


def enable(ctx):
    fields(ctx.request.json())
    return 200, _shape(ctx.app.endpoints.enable(ctx["endpoint_id"]))


def disable(ctx):
    fields(ctx.request.json())
    return 200, _shape(ctx.app.endpoints.disable(ctx["endpoint_id"]))


def list_deliveries(ctx):
    found = ctx.app.deliveries.of_endpoint(ctx["endpoint_id"], ctx.request.query.get("status"))
    return 200, page(found, ctx.request.query)


def list_dead_letters(ctx):
    return 200, page(ctx.app.deliveries.dead(ctx.request.query.get("endpoint_id")), ctx.request.query)


def replay(ctx):
    fields(ctx.request.json())
    return 200, ctx.app.deliveries.replay(ctx["delivery_id"])


def replay_all(ctx):
    fields(ctx.request.json())
    return 200, {"replayed": ctx.app.deliveries.replay_all(ctx["endpoint_id"])}


def add_routes(router):
    router.add("GET", "/v1/webhook-endpoints", "viewer", list_endpoints)
    router.add("POST", "/v1/webhook-endpoints", "manager", create_endpoint)
    router.add("GET", "/v1/webhook-endpoints/{endpoint_id}", "viewer", get_endpoint)
    router.add("PUT", "/v1/webhook-endpoints/{endpoint_id}", "manager", update_endpoint)
    router.add("DELETE", "/v1/webhook-endpoints/{endpoint_id}", "manager", delete_endpoint)
    router.add("POST", "/v1/webhook-endpoints/{endpoint_id}/rotate-secret", "manager", rotate_secret)
    router.add("POST", "/v1/webhook-endpoints/{endpoint_id}/enable", "manager", enable)
    router.add("POST", "/v1/webhook-endpoints/{endpoint_id}/disable", "manager", disable)
    router.add("GET", "/v1/webhook-endpoints/{endpoint_id}/deliveries", "viewer", list_deliveries)
    router.add("POST", "/v1/webhook-endpoints/{endpoint_id}/replay", "manager", replay_all)
    router.add("GET", "/v1/dead-letters", "viewer", list_dead_letters)
    router.add("POST", "/v1/dead-letters/{delivery_id}/replay", "manager", replay)
