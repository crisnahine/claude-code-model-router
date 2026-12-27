# 11. A new configuration loader, with the old promises

Accepted, 2026-08-24.

`confload.py` was written for one service in 2017. It is one class with one method of a hundred lines that parses, includes,
merges and adds in a single pass over a shared table. Nobody dares to touch it. The last two changes to it both broke a
terminal, and each took a day to find.

**Decision.** We write it anew as a package of small modules that can be tested by themselves: syntax, files, layers,
references, secrets, values. It has the same calls, so the services change one line.

**What must not change** is all that `docs/config/` says. Eleven terminals have files that we can't see, and they were
written by those pages. A terminal that gets the release on a Sunday night must find its services running on
Monday with the very same values.

**What may change** is what `docs/config/not-promised.md` names, and everything that no page speaks of.

The old module stays in the repository for one release, to compare.
