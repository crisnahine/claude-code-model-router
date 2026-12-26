"""GET /health."""
from lanebook.http.messages import json_response


def add_routes(router):
    router.add("GET", "/health", health)


def health(app, request):
    return json_response(*app.health.report())
