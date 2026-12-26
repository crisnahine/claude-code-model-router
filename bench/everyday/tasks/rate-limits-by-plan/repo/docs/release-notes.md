# Release notes

## 1.14 (8 January 2027)
- The report shows which key a key replaces.
- `HEAD` is no longer passed on. It never worked for tiles.

## 1.13 (24 November 2026)
- New routes: `/v1/contours/{area}` and `/v1/elevation/profile`.
- Exports can be deleted.

## 1.12 (5 October 2026)
- Keys have a last day. Keys without one go on as before.
- The access log no longer has the query in it.

## 1.11 (2 September 2026)
- `/v1/isochrone` is cached for two minutes.
- Fixed: a route with a parameter at the end matched a longer path.

## 1.10 (17 July 2026)
- One cache for all customers (decision 9).
