# Upgrading from httpkit 1 to httpkit 2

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
