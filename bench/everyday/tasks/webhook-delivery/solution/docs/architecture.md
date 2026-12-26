# Architecture

One process, one thread, one SQLite file. `App` (stallbook/app.py) puts the parts together, and there is one of it per
process. A test makes its own with a `FixedClock`, a transport of its own and a database in a temporary folder.

```
 counter screens, web shop          partners' servers, mail relay
            |                                   ^
            v                                   |
   http/server.py                            net.py  (the transport)
            |                                   ^
            v                                   |
   http/router.py -> routes_*.py             notices.py
            |                                   ^
            v                                   |
   markets, traders, bookings, invoices ---- App.tick()
            |                                   |
            v                                   v
   events.py (the log)  <------------------  audit.py
            |
            v
         db.py (SQLite)
```

## Three ways in

- `App.handle(request)` answers one request of the API.
- `App.tick()` runs the background jobs, in this order: holds that ran out are let go, the audit log catches up with the
  event log, the waiting notices go to the mail relay, and the webhooks go out ([webhooks.md](webhooks.md)). The server calls it every few seconds, between two requests.
- `App.nightly()` deletes what is old enough (stallbook/maintenance.py). Events go after 14 days, sent notices after 30, webhook
  deliveries after 7 and dead ones after 30.

## Changes and events

A service changes the database and records the event of the change in the same transaction
([decision 2](decisions.md)). `Database.transaction()` inside another one joins it, so services can call
each other freely. Outside a transaction each statement commits by itself.

What needs to happen because of a change, but isn't part of it, reads the event log or a table of its own later, in
`tick()`. A reader of the log keeps a cursor in the table `cursors`: the `seq` of the last event it is done with.
`EventLog.after`, `cursor` and `move_cursor` are for that. The nightly clean-up leaves an event alone until every cursor
has passed it.

## The database

`Database` runs the migrations when it opens a file: stallbook/migrations holds one SQL file per step, numbered, and
the table `schema_migrations` says which ones a file has had. **A migration that was released is never edited.** A
change of the tables is a new file with the next number. The office's database has had all that are in the repository
today, and has been in use since 2024.

SQLite takes one writer at a time. The counter screens write all day long, and so does the web shop through its own
process, so a transaction must be short: read what you need, write, commit. Never wait for another server inside one.
`PRAGMA foreign_keys` is on.

## The transport

Whatever leaves the process goes through `App.transport` (stallbook/net.py): `post(url, headers, body, timeout)` returns
a `Response` or raises `TransportError`. Nothing else opens a connection.
