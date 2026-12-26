# Decisions

Why things are as they are, the oldest first. A decision that was changed later says so.

## 1. SQLite and the standard library

*March 2024, Ottoline Farrant and Ruben Asquith-Vale*

Eight markets with some 250 pitches make fewer than 2,000 bookings a week. The office has one server and nobody whose job is to
look after a database.

We keep everything in one SQLite file and use nothing but Python's standard library. A backup is a copy of a file. An upgrade of
the server's Python is the only thing that can break us from outside.

What we give up: many writers at a time. A write transaction has to be short, and no code may wait for another machine while it
holds one. We looked at the counter screens on the busiest morning of the year (Saturday before Christmas, 41 writes in the
worst minute) and are far from the limit.

## 2. An event log in the database

*June 2024, Ruben Asquith-Vale*

Mail went out from inside `confirm()`. When the relay was slow, the counter was slow. When the transaction failed after the mail,
a trader had a confirmation for a booking that didn't exist.

Now a change records an event in its own transaction, and everything that follows from it reads the log later. There is no
queue to run and nothing gets lost between two systems.

- `seq` gives the order. It comes from SQLite and is never used twice.
- Readers are independent: each has a cursor and goes at its own pace.
- An event is a statement about the past. It holds what the thing looked like then, so a reader never has to look up what it
  looks like now.

Events aren't an archive. The audit log is, and events are deleted after two weeks. When we need something of an event for
longer, the reader that needs it keeps its own copy.

## 3. One thread

*September 2024, Ruben Asquith-Vale*

We tried the background jobs in a second thread. It needed a second connection, a lock around the clock in the tests, and care
in every service that nobody remembered to take after a month. The gain was a tick that didn't hold up a request for a
few hundred milliseconds.

One thread answers the requests and runs the jobs between them. A job that talks to other servers has a time limit for each
request, and does its work in small steps that are each complete, so that a stop at any moment loses nothing.

We'll look at this again when a tick regularly takes more than two seconds.

## 4. Webhooks for partners

*November 2025, Ottoline Farrant and Imke Sandoval*

Two partners ask our API every minute whether something changed: the town's visitor app (Lantern & Quay) and the firm that
puts up the barriers (Hollis Barrier Hire). Three more have asked for the same. We'll send them the events instead.

What we talked about:

- **At least once, not exactly once.** We can't know whether a server that didn't answer has done the work. Each delivery has an ID
  that stays the same, and partners drop what they have seen.
- **In order, but only where order matters.** Lantern & Quay had a booking come back to life with another supplier, because
  the cancellation overtook the confirmation. Events about one booking go one after the other. One booking that is stuck
  must not hold up the rest: on market days that would be everybody.
- **Give up at some point, and keep what we gave up on.** A server that is down over a weekend gets its events after a word with
  us, by a replay from the counter screen.
- **Signed.** A URL gets around. The signature shows that the request is ours, and the time in it stops an old one from being
  sent again by somebody else.

The register of endpoints and its routes came first (3.7), so that partners could enter their addresses. The sending is
specified in [webhooks.md](webhooks.md).
