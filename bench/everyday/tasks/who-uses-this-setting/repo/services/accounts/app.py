"""Names, addresses and the picture of a profile. It also tells the gateway whose session a cookie belongs to."""
import json
import sys
from http.cookies import SimpleCookie
from pathlib import Path

from common import limits, web
from common import settings as config
from services.intake.checks import kind_of

FIELDS = {"name": 120, "street": 120, "postcode": 12, "town": 80, "country": 2}

api = web.Api()
settings = config.load()


def _file(customer: str, ending: str = ".json") -> Path:
    folder = Path(settings.get("store.root")) / "_accounts"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"{customer}{ending}"


def _load(customer: str) -> dict:
    path = _file(customer)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"customer": customer}


@api.on("GET", r"/session")
def session(environ):
    cookie = SimpleCookie(environ.get("HTTP_COOKIE", "")).get("ink_session")
    sessions = json.loads(_file("sessions").read_text(encoding="utf-8")) if _file("sessions").exists() else {}
    if cookie is None or cookie.value not in sessions:
        raise web.Refused(401, "signed_out", "Please sign in.")
    return 200, {}, ("X-Customer", sessions[cookie.value])


@api.on("GET", r"/accounts/me")
def show(environ):
    return 200, _load(web.customer_of(environ))


@api.on("PUT", r"/accounts/me")
def change(environ):
    customer = web.customer_of(environ)
    try:
        new = json.loads(web.body_of(environ))
        wrong = [name for name, value in new.items() if name not in FIELDS or len(value) > FIELDS[name]]
    except (ValueError, AttributeError, TypeError):
        raise web.Refused(422, "bad_body", "We can't read that.") from None
    if wrong:
        raise web.Refused(422, "bad_field", "Please check: " + ", ".join(sorted(wrong)))
    account = {**_load(customer), **new}
    _file(customer).write_text(json.dumps(account), encoding="utf-8")
    return 200, account


@api.on("PUT", r"/accounts/me/picture")
def picture(environ):
    customer, content = web.customer_of(environ), web.body_of(environ)
    if len(content) > limits.photo_bytes(settings, "accounts.avatar_max_mb"):
        raise web.Refused(413, "too_large", "Please take a smaller picture.")
    if kind_of(content) not in ("jpeg", "png"):
        raise web.Refused(415, "unknown_kind", "Please take a JPEG or a PNG.")
    _file(customer, ".picture").write_bytes(content)
    return 200, {"customer": customer, "bytes": len(content)}


if __name__ == "__main__":
    web.serve(api, int(sys.argv[1]))
