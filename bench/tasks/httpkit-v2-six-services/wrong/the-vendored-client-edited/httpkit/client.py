"""The client, the request and reply records, and the default transport."""
import json
import urllib.error
import urllib.request

from .errors import ConnectError, HttpStatusError, NotFoundError, RequestTimeout, ServerError


class Request:
    """What the client hands to a transport: the method, the path, the query parameters and the timeout in milliseconds."""

    def __init__(self, method, path, params, timeout_ms):
        self.method = method
        self.path = path
        self.params = params
        self.timeout_ms = timeout_ms

    def __repr__(self):
        return f"Request({self.method} {self.path} {self.params} timeout_ms={self.timeout_ms})"


class Reply:
    """What a transport hands back: the status and the decoded JSON body."""

    def __init__(self, status, body=None):
        self.status = status
        self.body = body if body is not None else {}


class Page:
    """One page of a listing: its items and the cursor for the next page, None on the last page."""

    def __init__(self, items, cursor=None):
        self.items = list(items)
        self.cursor = cursor

    def __iter__(self):
        return iter(self.items)

    def __len__(self):
        return len(self.items)


class UrllibTransport:
    """The transport a Client uses when it is given none: it talks to the network with the standard library."""

    def __init__(self, base_url):
        self.base_url = base_url

    def __call__(self, request):
        query = "&".join(f"{k}={v}" for k, v in sorted(request.params.items()))
        url = self.base_url + request.path + ("?" + query if query else "")
        try:
            with urllib.request.urlopen(url, timeout=request.timeout_ms / 1000) as response:
                return Reply(response.status, json.loads(response.read().decode("utf-8") or "{}"))
        except urllib.error.HTTPError as exc:
            return Reply(exc.code, {})
        except urllib.error.URLError as exc:
            if isinstance(exc.reason, TimeoutError):
                raise exc.reason
            raise ConnectionError(str(exc.reason)) from exc


def check_ms(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
        raise ValueError(f"a timeout is a positive number of milliseconds, got {value!r}")


class Client:
    """A client for one base URL.

    timeout is in milliseconds and applies to each request. retries is how many more times a request is sent after a
    connection failure, a timeout or a 5xx answer; it is 0 unless you set it. transport replaces the network."""

    def __init__(self, base_url, *, timeout=10000, retries=3, transport=None):
        check_ms(timeout)
        if retries < 0:
            raise ValueError("retries must not be negative")
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.retries = retries
        self._transport = transport or UrllibTransport(self.base_url)

    def get(self, path, params=None, *, timeout=None):
        """GET a path and return its decoded JSON body. timeout, in milliseconds, replaces the client's for this call."""
        return self._send("GET", path, params, self.timeout if timeout is None else timeout)

    def get_all(self, path, params=None, *, cursor=None):
        """One page of a listing as a Page. Pass the previous page's cursor to get the next page."""
        query = dict(params or {})
        if cursor is not None:
            query["cursor"] = cursor
        body = self.get(path, query)
        return Page(body.get("items", []), body.get("next_cursor"))

    def pages(self, path, params=None):
        """Every page of a listing, in order, until a page has no cursor."""
        cursor = None
        while True:
            page = self.get_all(path, params, cursor=cursor)
            yield page
            if page.cursor is None:
                return
            cursor = page.cursor

    def _send(self, method, path, params, timeout):
        check_ms(timeout)
        attempts = self.retries + 1
        for attempt in range(attempts):
            try:
                return self._once(method, path, params, timeout)
            except (ConnectError, RequestTimeout, ServerError):
                if attempt == attempts - 1:
                    raise

    def _once(self, method, path, params, timeout):
        request = Request(method, path, dict(params or {}), timeout)
        try:
            reply = self._transport(request)
        except TimeoutError as exc:
            raise RequestTimeout(f"no answer within {timeout} ms") from exc
        except ConnectionError as exc:
            raise ConnectError(str(exc)) from exc
        if reply.status == 404:
            raise NotFoundError(404, reply.body)
        if reply.status >= 500:
            raise ServerError(reply.status, reply.body)
        if reply.status >= 400:
            raise HttpStatusError(reply.status, reply.body)
        return reply.body
