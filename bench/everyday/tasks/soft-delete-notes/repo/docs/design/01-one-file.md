# 1. One SQLite file

*Agreed 2025-02-03.*

Four garden centres, about thirty people, a few thousand notes. A database server would be one more thing that nobody here
knows how to repair. So all data is in one SQLite file, and the web server and the cron jobs open it side by side. Writes go
through `db.transaction`, which takes the lock at once, so that two writers wait for each other instead of failing halfway.

A backup is JSON and not a copy of the file. We can read it when the file is broken, and an older one goes into a newer
version of the program.
