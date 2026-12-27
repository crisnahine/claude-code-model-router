"""GET /health."""
from lanebook import __version__
from lanebook.http.messages import json_response


def add_routes(router):
    router.add("GET", "/health", health)


def health(app, request):
    return json_response(200, {"status": "ok", "version": __version__})
