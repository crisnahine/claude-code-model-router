# Orders

The grid operator sends an order as JSON to `POST /orders`:

```json
{ "id": "TN-20931", "revision": 1, "connection": "OST-7", "percent": 60, "from": "2026-11-03T09:30:00Z", "until": "2026-11-03T13:00:00Z" }
```

- **ORD-1.** An order limits what the parks at one connection may deliver together, in percent of the connection's installed power.
- **ORD-2.** `percent` is a whole number from 0 to 100. With 0, the parks may deliver nothing at all. 100 is an order like any other, and
  the parks get their set points for it too.
- **ORD-3.** An order holds from the moment `from`, which is part of it, up to the moment `until`, which isn't. If `until` is `null`, it holds
  until a later revision ends it.
- **ORD-4.** If more than one order holds for a connection, the lowest limit counts.
- **ORD-5.** The operator can change an order by sending it again with the same `id` and a higher `revision`. It then takes the place of the one before.
  If the revision isn't higher than the one we have, the message came late or twice. It changes nothing and gets the answer `accepted`.
- **ORD-6.** The installed power of a connection is the AC power of all its parks together. Parks that are out of service count as well, since the
  operator reckons with them too.
