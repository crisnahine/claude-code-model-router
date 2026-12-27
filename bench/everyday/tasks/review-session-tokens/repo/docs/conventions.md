# Conventions

**Time.** Our three houses are in Reykjavik, where the clock shows UTC all year, so there is one time for everything.
The database has it as text, `2026-11-03T10:15:00Z`, which sorts by itself. Code asks `clock.now()`, never the system.

**Money.** Whole kronur, in an `int`. The krona has no smaller coin.

**The database.** Whatever writes in more than one step does so in `db.transaction`. It takes the write lock at its
start, commits when the block ends, and rolls everything back when an exception leaves the block. Transactions don't
nest, so a function that opens one says so in its docstring.

**Migrations.** Numbered files in `alderwick/migrations/`, run in order, never edited once they have shipped.

**Errors.** A rule that says no raises a subclass of `Refused`. The web layer turns it into an answer with its status.
Anything else that is raised is a fault of ours and becomes a 500.

**Members.** A member has the role `member` or `manager`. Members are never deleted, since invoices point at them.
Someone who leaves is deactivated: they can't sign in or do anything, and their bookings to come are cancelled.
