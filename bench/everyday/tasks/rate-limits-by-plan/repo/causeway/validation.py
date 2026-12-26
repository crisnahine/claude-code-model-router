"""Looks at the body of a request before it goes anywhere."""
from causeway.errors import GatewayError

MAX_BODY = 1024 * 1024


def check(request):
    if len(request.body) > MAX_BODY:
        raise GatewayError(413, "body_too_large", f"A body can have {MAX_BODY} bytes at most.")
    kind = (request.header("Content-Type") or "").split(";")[0].strip().lower()
    if request.body and kind != "application/json":
        raise GatewayError(415, "body_not_json", "Send the body as application/json.")
