# Conventions

## Money

Amounts are whole minor units (cents, pence) in an `int`, always next to a currency. We never keep an amount in a
`float`. `money.format_amount` writes one for people. Dividing an amount rounds down with `money.share`, and whoever
divides sees to the cents that are left over.

## Time

Every time is UTC. The database holds them as text, `2026-11-03T10:15:00Z`, so they sort as text. Code asks
`clock.now()` for the time and never the system, so that a test can set it.

## The database

A function that writes in more than one statement does so inside `db.transaction`. That takes the write lock at once,
so what is read inside it can't change before the commit. Transactions don't nest: a function that opens one says so.

Nothing that talks to another system runs inside a transaction. Write down what is about to happen, commit, then call.

Migrations are numbered files in `shop/migrations/`. One that has shipped is never edited. A new column or table gets
its rows for what is already in the database in the same migration.

## People

`Caller` is whoever asks for something: a customer, a member of staff, or the shop itself (`people.SYSTEM`), which runs
the jobs. Staff have the role `staff` or `supervisor`. A supervisor may do all that staff may.

What changes money or stock leaves a line in the audit log with the id of the caller who did it.

## Errors

A rule that says no raises a subclass of `ShopError`, which the API turns into an answer with that error's status. A
nightly job logs such a refusal and goes on with the next item. Any other exception is a fault in our code: it ends the
job, and whoever is on call gets a page.
