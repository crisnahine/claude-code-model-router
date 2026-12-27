"""The app for a WSGI server."""
import http.client
import http.cookies

from alderwick import config, db
from alderwick.web.app import App
from alderwick.web.http import Request
from alderwick.web.ratelimit import RateLimit

_BIGGEST_BODY = 256 * 1024
_limit = RateLimit()


def _cookies(header):
    try:
        return {name: morsel.value for name, morsel in http.cookies.SimpleCookie(header).items()}
    except http.cookies.CookieError:
        return {}


def _request(environ):
    headers = {key[5:].lower().replace("_", "-"): value for key, value in environ.items() if key.startswith("HTTP_")}
    length = min(int(environ.get("CONTENT_LENGTH") or 0), _BIGGEST_BODY)
    return Request(
        method=environ["REQUEST_METHOD"],
        path=environ.get("PATH_INFO") or "/",
        address=environ.get("REMOTE_ADDR", ""),
        headers=headers,
        cookies=_cookies(headers.get("cookie", "")),
        body=environ["wsgi.input"].read(length),
    )


def application(environ, start_response):
    if not config.SIGNING_KEY:
        raise RuntimeError("ALDERWICK_SIGNING_KEY isn't set")
    conn = db.open_database(config.DATABASE)
    try:
        response = App(conn, _limit).handle(_request(environ))
    finally:
        conn.close()
    body = response.encoded()
    headers = [("Content-Type", response.content_type), ("Content-Length", str(len(body)))]
    headers.append(("Cache-Control", "no-store"))
    for name, value in response.cookies.items():
        age = 0 if value is None else 86400 * config.COOKIE_SESSION_DAYS
        headers.append(("Set-Cookie", f"{name}={value or ''}; Path=/; Max-Age={age}; HttpOnly; Secure; SameSite=Lax"))
    start_response(f"{response.status} {http.client.responses.get(response.status, 'Unknown')}", headers)
    return [b"" if environ["REQUEST_METHOD"] == "HEAD" else body]
