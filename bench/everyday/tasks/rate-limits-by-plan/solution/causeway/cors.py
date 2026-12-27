"""Headers for scripts that call us from a browser."""
from causeway.http import Response

EXPOSED = ("X-Request-Id", "RateLimit-Scope", "RateLimit-Limit", "RateLimit-Remaining", "RateLimit-Reset", "Retry-After")
ALLOWED_HEADERS = ("Authorization", "Content-Type")
MAX_AGE = 86400


def is_preflight(request):
    return (request.method == "OPTIONS" and request.header("Origin") is not None
            and request.header("Access-Control-Request-Method") is not None)


def preflight(request, router):
    methods = router.methods(request.path)
    if not methods:
        return Response(404)
    return Response(204, {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Methods": ", ".join(methods),
                          "Access-Control-Allow-Headers": ", ".join(ALLOWED_HEADERS), "Access-Control-Max-Age": str(MAX_AGE)})


def headers(request):
    """What a response to this request needs, on top of its own headers."""
    if request.header("Origin") is None:
        return {}
    return {"Access-Control-Allow-Origin": "*", "Access-Control-Expose-Headers": ", ".join(EXPOSED), "Vary": "Origin"}
