# Rules for a migration

`tools/migrate.py` runs the files of `migrations/` in the order of their numbers, each of them once. It keeps the
numbers that ran in `schema_migrations`.

1. The first line names the stage that the file opens: `-- stage: expand`. `python tools/migrate.py --stage expand` runs
   every file up to and including that stage that has not run yet.
2. A file runs in one transaction with `lock_timeout` set to 3 seconds. If it can't get its lock in that time it fails,
   changes nothing and is tried again later.
3. An index on a table that has rows is built with `CREATE INDEX CONCURRENTLY`, since a plain `CREATE INDEX` stops all
   writes to the table until it is done. PostgreSQL refuses `CONCURRENTLY` inside a transaction. So the second line of
   such a file is `-- transaction: off`, and the file holds that one statement.
4. A table that the same file creates is empty. Its keys and indexes need nothing special.
5. A `CHECK` on a table that has rows is added as `NOT VALID`, which holds for new and changed rows from then on and
   doesn't read the old ones. A later file validates it. That reads the table without stopping writes.
6. We don't use `SET NOT NULL` on a large table. A validated `CHECK (... IS NOT NULL)` does the same.
7. A column that code stops writing must accept a row without it. It may be `NOT NULL` only if it has a default.
8. No down files. We set the stage back, or write a new migration.
9. A dropped column takes its indexes along. That is all that drops them.

An index build that fails halfway leaves an invalid index. Drop it by hand and run the file again.
