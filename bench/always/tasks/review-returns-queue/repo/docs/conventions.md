# Conventions

**Money** is whole pence in an `int`. `money.text` writes it for people.

**Time** is UTC, and so is the clock on the wall of the house, all year. The database has times as text, `2026-11-03T10:15:00Z`.
Such texts sort and compare like the times that they stand for, and that is how we compare them. Code asks `clock.now()` and never
the system, so that a test can set the time.

**The database.** Whoever writes in more than one statement does it inside `db.transaction`. That takes the write lock at once, so what
is read inside can't change before the end. Transactions don't nest. A function that has to be called inside one says so in its
docstring, and all others that write open their own.

Seats, orders and the like are read once and handed on as tuples. A change goes to the database, not into the tuple.

A migration that has shipped is never edited. One that brings a new table also fills it with what is already known.

**Mail** goes out through a table: `mail.queue` writes a line into it, and another program sends it. So it can be called inside a
transaction, and nothing is sent when that fails.

**Refusals.** A rule that says no raises a subclass of `BoxOfficeError`. The web turns it into an answer with the status of that error.
For what belongs to somebody else the answer is 404, the same as for what doesn't exist. Every answer has a JSON body, also after a
`DELETE`.
