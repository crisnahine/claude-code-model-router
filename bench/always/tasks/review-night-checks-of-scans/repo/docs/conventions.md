# Conventions

## The database

A function that writes in more than one statement does so inside `db.transaction`. Transactions don't nest. A function
that has to be called inside one says so.

Values go into SQL as parameters. A name that comes from a constant in our own code can be formatted in.

Migrations are numbered files, and one that has run anywhere is never changed. SQLite can't change a constraint, so a
table that needs another one is made anew and filled from the old one. Everything that the old table had and that isn't
meant to change has to be in the new one.

## Files and rows

The file comes first and the row after it. If something breaks in between, there is a file that no row speaks of, which
does no harm. The other way round we would believe in a copy that isn't there.

## Time

Times are UTC and stand in the database as text, `2026-11-03 22:10:00`, which sorts by time. Code asks `clock.now()`, so
that a test can set it. The hours of the night in `config` are UTC as well.

## Events

What happens to a scan leaves an event: `events.log`. Events are never changed. The monthly report counts them.

## Mails

`mail.queue` puts a mail into the outbox, and a program of its own sends it. What may stand in a mail is in
[access](access.md).
