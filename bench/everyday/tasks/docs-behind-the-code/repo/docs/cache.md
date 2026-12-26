# The cache

## What is kept

Skerry keeps the body of each object that an upstream answers with a 200, under the path that the client asked for. It
also remembers a 404 and a 410, so that a client that looks for a package in the wrong place doesn't send a request
upstream each time. Nothing else is kept: neither redirects nor errors.

An object that is larger than `cache.max_object` is passed on and forgotten. Set that option below the size of your disk
images if you don't want them to push everything else out.

## For how long

An object is served from the store for as long as `cache.ttl` says. After that, the next client that asks for it waits
for the upstream. The time for which a miss is remembered is an option of its own, `cache.negative_ttl`, and is usually
much shorter: somebody who has just published a package doesn't want to wait for it.

With `cache.offline`, both times stop to matter. Skerry then serves whatever it has, however old, and asks nobody. Use it
when an index is down for the day, or before you take a rack on the road.

## What goes first

A sweep looks at the size of the store. While the store is within `cache.max_size`, the sweep does nothing. Otherwise it
deletes the objects that were used longest ago, and it goes on until the store is a good bit smaller than it may be. How
much smaller is up to `cache.low_water`. A wide gap means few and long sweeps, and a narrow one means many short ones.

The store can be larger than its limit between two sweeps. Leave some room on the disk for what your clients can fetch
in that time.

## On disk

```
/var/cache/skerry/
  3f/
    3f9c...e1         the body
    3f9c...e1.json    its path, size, checksum and times
```

The name is a hash of the path. A body without its `.json` is left from a crash, and you can delete it. To empty the
store, stop Skerry, delete the folders and start again.

Each body is compared with its checksum before it is served. If it doesn't match, Skerry drops it and asks the upstream,
and the client doesn't notice.

## Is it any good?

Turn the metrics on and compare two counters: `skerry_requests_total{outcome="hit"}` and the same with
`outcome="miss"`. For build machines, nine hits in ten is usual after a week. If you see much less, look for clients that
add something to each address, such as a time.
