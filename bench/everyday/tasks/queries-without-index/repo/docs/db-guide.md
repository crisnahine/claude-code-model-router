# Database guide

For everyone who writes a migration or a query. Section 4 is the one that reviews come back to most.

## 1. The basics

One database, one schema, one application user. We talk to it with psycopg, and `hirebook/db.py` has the few helpers
that every query module uses. Money is in cents as `bigint`, days are `date`, and moments are `timestamptz`. A status is
`text` with a check in the application, because we changed the lists too often for an enum.

## 2. Migrations

2.1 A migration is one file, `NNNN_what_it_does.sql`, and runs in the order of its number. Never edit one that has run:
write another.

2.2 The part under `-- migrate:up` is what runs. The part under `-- migrate:down` undoes it, and runs only when somebody
rolls the migration back by hand. We have never had to do that in production.

2.3 Add a column as nullable, fill it, and only then make it `NOT NULL`. On `bookings`, `booking_lines` and `audit_log`
do each of the three in a migration of its own.

2.4 A new index on a table of more than 100,000 rows is built outside working hours. Say in the pull request how long it
took on staging.

2.5 Drop an index only when `pg_stat_user_indexes` shows no scans over a whole quarter. The month-end reports use
indexes that nothing else touches.

## 3. Queries

3.1 Every statement is a constant in a module of `hirebook/queries/`, with a function under it that runs it. A name says
what comes back (`FOR_CUSTOMER`, `OPEN_FOR_ASSET`), not where it is used.

3.2 Values are always parameters, `%(name)s`. Because psycopg reads the percent sign, a literal one is written twice:
`LIKE 'WEB-%%'` reaches the database as `LIKE 'WEB-%'`.

3.3 A part that several statements share is a constant whose name starts with an underscore. It holds SQL text only,
never a value from outside.

3.4 For a search with `LIKE`, build the pattern with `starts_with`, `contains` or `ends_with` of `hirebook/db.py`, which
escape what the user typed.

3.5 Name the columns you need. `SELECT *` has broken a deploy twice.

## 4. Unindexed queries

We call a query **unindexed** when it can use no index under the rules of this section. Such a query reads a whole table
each time it runs. The rules are a little stricter than PostgreSQL's planner, which can sometimes get something out of
an index where they say it can't. In a review the rules decide, not the planner.

4.1 **What is judged.** Every whole SQL statement in `hirebook/queries/`, so each constant there whose name doesn't start
with an underscore. A statement is judged as one thing: it can use an index as soon as one condition can, wherever that
condition stands: in a `WHERE`, in an `ON`, or inside a subquery, a CTE or an arm of a `UNION`. Rule 4.9 is the only
other way. That does let through some queries that still read one of their tables whole. We look at those by hand.

4.2 **Which indexes there are.** Those of `db/schema.sql`, as changed by the up part of every migration. A primary key
and a `UNIQUE` constraint each bring an index on their columns, in the order in which they are written. A foreign key
brings none. When a constraint is dropped its index goes with it, and when a column is dropped every index and
constraint that contains the column goes too. Giving a table, a column or an index another name changes nothing else.

4.3 **The first column.** An index serves a condition on its first column. A condition on any later column can't use the
index by itself, only together with one on the first.

4.4 **The conditions that count.** A column compared by `=`, `<`, `<=`, `>`, `>=`, `BETWEEN`, `IN` or `= ANY`, a column
that `IS NULL`, and a column that is `LIKE` a pattern that starts with fixed text. When the pattern is a parameter, the
function under the statement shows how it starts. These don't count: `<>`, `IS NOT NULL`, `NOT IN` and every other
condition with a `NOT` in front, `ILIKE`, and a `LIKE` whose pattern starts with `%`. Nor does a condition whose other
side is a column of the same row, such as `updated_at > created_at`.

4.5 **Expressions.** The column has to stand by itself. Inside a function, a cast or a calculation (`trim(phone)`,
`closed_at::date`, `weight_kg * 2`) it can use only an index on that same expression, first in the index. The reverse
holds as well: an index on an expression doesn't serve the bare column. What is done to the value on the other side of
the comparison makes no difference.

4.6 **Partial indexes.** An index with a `WHERE` holds only the rows that meet it. A query can use such an index only when
the query's own conditions make sure that every row it is after is in there. For an index `WHERE kind IN ('a', 'b')`,
the condition `kind = 'a'` is enough, and `kind = %(kind)s` isn't, since nobody knows the value. What we happen to know
about our data doesn't count, only what the conditions say. The query needs a condition on the first column of the index
as well (4.3), or has to meet 4.9.

4.7 **Joins and subqueries.** A comparison between columns of two tables, or of two copies of one table, counts for the
column on each side, and each side is judged by the rules above. So `a.id = b.a_id` can use an index on `a.id` or one on
`b.a_id`. It makes no difference whether it is in a join of any kind, or in an `EXISTS` or `NOT EXISTS` that looks at a
row of the query around it.

4.8 **OR.** Conditions joined by `OR` count only when every arm has, by itself, a condition that can use an index. If one
arm has none, the whole `OR` is worth nothing. Conditions joined to it by `AND` are judged as usual.

4.9 **ORDER BY with LIMIT.** A query with both can walk an index in order and stop early. That counts when the first
thing in the `ORDER BY` is the first column of an index, in either direction, and the index is whole or 4.6 allows it.
An `ORDER BY` with no `LIMIT` doesn't count, nor does a `GROUP BY` or a `DISTINCT`.

4.10 **Never unindexed.** An `INSERT` with `VALUES`, since it looks for nothing, and a statement whose tables are all
reference tables. Those stay small, and [tables.md](tables.md) marks them. A statement that reads a reference table
together with any other table is judged like the rest.

## 5. Locks

5.1 Take rows in the order of their id. Dispatch and billing both lock bookings, and they met in the middle once.

5.2 The mail sender takes its rows with `FOR UPDATE SKIP LOCKED`, so two senders can run side by side. Don't copy that to
a job where a skipped row matters.

5.3 A transaction that talks to another system (the bank, the mail host) holds no locks while it waits.

## 6. Housekeeping

6.1 The nightly run deletes the sessions that have expired. The audit log is kept for seven years, because the insurers
ask for it.

6.2 `ANALYZE` runs by itself. After a migration that fills a column on a large table, run it by hand for that table.
