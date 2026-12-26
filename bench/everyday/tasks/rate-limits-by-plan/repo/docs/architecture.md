# How a request goes through

`Gateway.handle(request, now)` answers one request. One gateway process handles one request at a time, and `now` never goes
back from one call to the next, though two calls can have the same `now`. What a gateway remembers is in memory and is gone
when it stops.

1. **Preflight.** An `OPTIONS` request from a browser is answered at the door (`cors.py`).
2. **Route.** `router.py` finds the route in `config/routes.json`, or the answer is 404 or 405.
3. **Key.** `auth.py` finds the customer by the token. A missing, unknown, revoked or expired key gives 401. A suspended
   customer or a key without the scope of the route gives 403. Routes without a scope need no key.
4. **Body.** `validation.py` refuses a body that is too large (413) or that isn't JSON where JSON is due (415).
5. **Cache.** Some `GET` routes keep their answers for a while (`cache_seconds`). The cache is one for all customers, since
   maps are the same for everybody. `cache.py` has it.
6. **Upstream.** The gateway calls `send(service, request, now)`, which it was given at the start. In production that is
   `upstreams.py`; the tests pass a function. An `UpstreamError` becomes 502, an `UpstreamTimeout` 504. Any answer of a
   service is passed on as it is, a 500 or a 503 included.
7. **On the way out** each response gets `X-Request-Id`, and for browsers the headers of `cors.py`. Then the access log gets
   its line.

An error that the gateway makes itself has the body that `errors.md` describes.

Modules don't reach into each other's state. A step takes the request and `now`, and gives back a value or raises a
`GatewayError`.
