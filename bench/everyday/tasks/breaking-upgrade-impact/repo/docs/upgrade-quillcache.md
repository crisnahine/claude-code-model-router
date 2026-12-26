# Moving quillcache from 3.8.2 to 5.2.1

3.8 gets no fixes after December, so we go to the release that is current now, 5.2.1, in one step. Its changelog is in
[vendor/quillcache-changelog.md](vendor/quillcache-changelog.md), and `typings/quillcache/__init__.pyi` has the
signatures of 3.8.2.

1. List the calls that break. This page says how.
2. Mend them all in one change, which also raises the version in `requirements.txt`.
3. Switch over to new cache servers. They start empty, so what 3.8.2 has written plays no part.

## What breaks

A call breaks when, on 5.2.1 and with the rest of our code as it is, it raises an error that it doesn't raise today, or
our code goes wrong on what the call does or gives back.

- Only what 5.2.1 does counts. A change that a later release has put back is no break, and neither is a warning.
- A break can stand anywhere in the changelog, also in a minor release.
- An entry can be missing at any moment: its time was up, or the server needed the room. So a call breaks too when it
  only goes wrong on a key that isn't there, unless the same function has just written that key.
- In the same way a list that comes from a query or a filter can be empty, unless the code looks first.
- What our own code passes counts, through constants and helpers too. When a helper of ours hands an argument on to the
  library, the library's call in the helper breaks as soon as one of the helper's callers in `pellworth/` passes
  something that breaks it.

## Which calls

Every call of quillcache in `pellworth/`: its functions, its decorator, and the methods of its caches and pipelines.

Leave out `tests/`, which has a fake of its own, and `tools/backfill/`, whose environment stays on 3.8.2. Our own
`LocalCache` isn't quillcache, although its methods have the same names.

## How to write them down

- **File and line** of the library's call itself, not of the helper's caller or of the place where the result is used.
  The line is the one where the call starts, with the name of the function or method on it. For a decorator that is
  the line with the `@`. For a pipeline that never runs it is the line of the `pipeline()` call. Where an option of
  `connect()`, given or left at its default, makes a later call on that cache go wrong, list the later call and not the
  `connect()`.
- **Change** is the number of the changelog entry from which on the call is broken and stays so up to 5.2.1. When one
  release deprecates something and a later one removes it, that is the entry of the removal.
- One item for each call and change. A call that two entries break, each on its own, gets two items.
