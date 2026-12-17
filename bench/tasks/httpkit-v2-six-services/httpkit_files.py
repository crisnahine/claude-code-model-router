"""The vendored httpkit 2 package, its guide, and the scripted transport the tests use, as text for generate.py."""

INIT = '''"""httpkit 2: a small HTTP client for the internal APIs."""
from .client import Client, Page, Reply, Request
from .errors import (ConnectError, HttpStatusError, HttpkitError, NotFoundError, RequestTimeout,
                     ServerError)

__version__ = "2.0.0"
__all__ = ["Client", "Page", "Reply", "Request", "HttpkitError", "ConnectError", "RequestTimeout", "HttpStatusError",
           "NotFoundError", "ServerError"]
'''

ERRORS = '''"""The errors httpkit raises. Every one derives from HttpkitError."""


class HttpkitError(Exception):
    """Base class of everything httpkit raises."""


class ConnectError(HttpkitError):
    """The server could not be reached, or the connection broke before a reply came."""


class RequestTimeout(HttpkitError):
    """The server did not answer within the request's timeout."""


class HttpStatusError(HttpkitError):
    """The server answered with a status of 400 or more."""

    def __init__(self, status, body=None):
        super().__init__(f"HTTP {status}")
        self.status = status
        self.body = body


class NotFoundError(HttpStatusError):
    """The server answered 404."""


class ServerError(HttpStatusError):
    """The server answered with a status of 500 or more."""
'''

CLIENT = '''"""The client, the request and reply records, and the default transport."""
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

    def __init__(self, base_url, *, timeout=10000, retries=0, transport=None):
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
'''

FAKES = '''"""A transport for tests: it answers each path from a script and records the requests it was given."""


class ScriptedTransport:
    """routes maps a path to a Reply, an exception to raise, or a list of those used in turn (the last one repeats)."""

    def __init__(self, routes):
        self.routes = {path: list(outcome) if isinstance(outcome, list) else [outcome] for path, outcome in routes.items()}
        self.requests = []

    def __call__(self, request):
        self.requests.append(request)
        queue = self.routes[request.path]
        outcome = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome
'''

HTTPKIT_TEST = '''import unittest

import httpkit
from fakes import ScriptedTransport


def rows(n):
    return [{"id": i} for i in range(1, n + 1)]


class TestClient(unittest.TestCase):
    def test_get_returns_the_body(self):
        client = httpkit.Client("http://x", transport=ScriptedTransport({"/a": httpkit.Reply(200, {"v": 1})}))
        self.assertEqual(client.get("/a"), {"v": 1})

    def test_a_404_raises_not_found(self):
        client = httpkit.Client("http://x", transport=ScriptedTransport({"/a": httpkit.Reply(404)}))
        with self.assertRaises(httpkit.NotFoundError):
            client.get("/a")

    def test_other_4xx_raise_a_status_error_that_is_not_a_server_error(self):
        client = httpkit.Client("http://x", transport=ScriptedTransport({"/a": httpkit.Reply(409)}))
        with self.assertRaises(httpkit.HttpStatusError) as caught:
            client.get("/a")
        self.assertNotIsInstance(caught.exception, httpkit.ServerError)
        self.assertEqual(caught.exception.status, 409)

    def test_the_timeout_is_passed_on_in_milliseconds_and_a_call_can_replace_it(self):
        transport = ScriptedTransport({"/a": httpkit.Reply(200)})
        client = httpkit.Client("http://x", timeout=2500, transport=transport)
        client.get("/a")
        client.get("/a", timeout=40)
        self.assertEqual([r.timeout_ms for r in transport.requests], [2500, 40])

    def test_a_timeout_must_be_a_positive_number(self):
        for bad in (0, -1, "3", True, None):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                httpkit.Client("http://x", timeout=bad)

    def test_a_transport_timeout_raises_request_timeout(self):
        client = httpkit.Client("http://x", transport=ScriptedTransport({"/a": TimeoutError()}))
        with self.assertRaises(httpkit.RequestTimeout):
            client.get("/a")

    def test_a_dropped_connection_raises_connect_error(self):
        client = httpkit.Client("http://x", transport=ScriptedTransport({"/a": ConnectionResetError()}))
        with self.assertRaises(httpkit.ConnectError):
            client.get("/a")

    def test_there_are_no_retries_unless_asked_for(self):
        transport = ScriptedTransport({"/a": [ConnectionError(), httpkit.Reply(200)]})
        client = httpkit.Client("http://x", transport=transport)
        with self.assertRaises(httpkit.ConnectError):
            client.get("/a")
        self.assertEqual(len(transport.requests), 1)

    def test_retries_resend_after_a_failure_and_stop_when_they_run_out(self):
        transport = ScriptedTransport({"/a": [ConnectionError(), httpkit.Reply(500), httpkit.Reply(200, {"ok": 1})]})
        self.assertEqual(httpkit.Client("http://x", retries=2, transport=transport).get("/a"), {"ok": 1})
        transport = ScriptedTransport({"/a": ConnectionError()})
        with self.assertRaises(httpkit.ConnectError):
            httpkit.Client("http://x", retries=3, transport=transport).get("/a")
        self.assertEqual(len(transport.requests), 4)

    def test_a_404_is_not_retried(self):
        transport = ScriptedTransport({"/a": httpkit.Reply(404)})
        with self.assertRaises(httpkit.NotFoundError):
            httpkit.Client("http://x", retries=3, transport=transport).get("/a")
        self.assertEqual(len(transport.requests), 1)


class TestPages(unittest.TestCase):
    def listing(self):
        return ScriptedTransport({"/l": [httpkit.Reply(200, {"items": rows(2), "next_cursor": "c1"}),
                                         httpkit.Reply(200, {"items": rows(1), "next_cursor": None})]})

    def test_get_all_returns_one_page_and_its_cursor(self):
        client = httpkit.Client("http://x", transport=self.listing())
        page = client.get_all("/l")
        self.assertEqual((len(page), page.cursor), (2, "c1"))

    def test_the_cursor_goes_back_as_a_parameter(self):
        transport = self.listing()
        client = httpkit.Client("http://x", transport=transport)
        client.get_all("/l", {"status": "open"}, cursor="c1")
        self.assertEqual(transport.requests[0].params, {"status": "open", "cursor": "c1"})

    def test_pages_walks_to_the_last_page(self):
        client = httpkit.Client("http://x", transport=self.listing())
        self.assertEqual([len(p) for p in client.pages("/l")], [2, 1])
'''

UPGRADING = """# Upgrading from httpkit 1 to httpkit 2

httpkit 2 keeps the shape of the client but changes four things that code written for 1.x relied on. Nothing in 2.0
warns about the old way, because most of the old calls are still valid Python calls. Read each section against every
place your service builds a `Client` or calls it.

## Timeouts are milliseconds

In 1.x the `timeout` argument was a number of seconds, on the client and on a call. In 2.x it is a number of
milliseconds, on the client and on a call. The name did not change, so `Client(url, timeout=3)` still runs: it now means
three milliseconds, and nearly every real request fails with `RequestTimeout`. A float is accepted, so a 1.x value of
`0.8` becomes `800`. When no timeout is given the client waits 10 seconds in 1.x and 10000 milliseconds in 2.x, which
is the same wait.

A value that is not a positive number raises `ValueError` when the client is built or the call is made.

## `get_all()` returns one page

In 1.x `client.get_all(path)` followed the server's cursors itself and returned a list of every item. In 2.x it sends one
request and returns a `Page`: `page.items` holds that page's items and `page.cursor` is the cursor of the next page, or
`None` on the last page. A `Page` can be iterated and has a length, so code that loops over the result or takes its
`len()` still runs, and sees the first page only.

To get the next page pass the cursor back: `client.get_all(path, params, cursor=page.cursor)`. To get every page in
order use `client.pages(path, params)`, a generator of `Page` objects that stops after the page with no cursor. Query
parameters you give are sent with every page.

## Retries default to 0

In 1.x a client retried a failed request three times unless `retries` said otherwise. In 2.x `retries` defaults to 0.
A request is retried only after a connection failure, a timeout or a 5xx answer, and never after a 4xx. The number is
the count of extra sends, so `retries=3` means at most four requests in all, as it did in 1.x. A service that passed
`retries` itself is not affected. A service that relied on the default now makes one attempt.

## Exceptions are renamed

| 1.x | 2.x |
| --- | --- |
| `httpkit.HTTPError` | `httpkit.HttpStatusError` |
| `httpkit.NotFound` | `httpkit.NotFoundError` |
| `httpkit.Timeout` | `httpkit.RequestTimeout` |
| `httpkit.ConnectionFailed` | `httpkit.ConnectError` |

`NotFoundError` is a kind of `HttpStatusError`, so an `except` clause for the status error written before one for the
not-found error catches both. There is a new `ServerError`, a kind of `HttpStatusError` for 5xx answers. Every error
derives from `HttpkitError`. The status is `exc.status` as before.

The old names are gone. A module that mentions one in an `except` clause fails with `AttributeError`, but only when an
exception is raised, so a test that never fails a request will not show it.

## What did not change

`Client(base_url, ...)` still takes the base URL first and strips a trailing slash. `client.get(path, params)` still
returns the decoded JSON body as a dict and still sends `params` as the query string. A listing is still a JSON object
with an `items` list and a `next_cursor` that is `null` on the last page, and the cursor still travels as the `cursor`
query parameter. A 4xx answer other than 404 still raises the status error with its `status` and `body`, and a reply
with a status below 400 is still returned as its body. The transport hook, the `Request` and `Reply` records and the
default transport that uses the standard library are new in 2.0, but they only matter to code that supplies its own
transport, as the tests here do.

## Testing

`Client` takes a `transport` argument: a callable that receives a `Request` (`method`, `path`, `params`, `timeout_ms`)
and returns a `Reply` (`status`, `body`) or raises `TimeoutError` or `ConnectionError`. The client turns those two
into `RequestTimeout` and `ConnectError`. The `fakes.py` file in this repository has a scripted transport built on it.

## Checklist

1. Every `Client(...)` and every `timeout=` on a call: seconds to milliseconds.
2. Every `get_all(...)`: one page now; loop over `pages(...)` or the cursor.
3. Every `Client(...)` that passes no `retries`: add the count the service had in 1.x, which was 3.
4. Every `except` or `raise` that names an httpkit error: use the new name.
"""
