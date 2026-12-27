# The two books

A sync asks the same things of both. `DeskBook` and `RoundsBook` in `bookbridge/books/memory.py` do them in memory,
`DeskFile` and `RoundsFile` on a JSON file, and `RoundsService` asks the server that the phones use.

An entry is a dict:

    {"id": "D00131", "rev": 1312,
     "fields": {"name": "...", "farm": "...", "town": "...", "notes": "...", "phones": [...], "emails": [...], "tags": [...]},
     "changed": {"name": "2026-11-03T09:14:05Z", ...}}

`fields` has all seven fields, and [entries.md](entries.md) says what is in them. `changed` has the time of the last edit
of each. The desk writes these times in UTC, with a `Z`. The phones write local time with the offset that the phone had
at that moment, such as `2026-11-03T10:14:05+01:00`. Offsets differ with the season, and with where a vet's phone was set up.

`rev` grows with each change of the entry, whoever makes it. IDs mean nothing outside their book and are never used again.

## What a sync can ask

**`changes(token=None)`** returns `{"entries": [...], "deleted": [...], "token": "..."}`: the entries that were created or
written after the token was given, whole and as they are now, the IDs that were deleted after it, and a token for the
next time. Without a token it is every entry of the book and nothing in `deleted`. Everything that changes a book counts,
also what the sync itself wrote.

A book remembers a deletion for some time, 90 days at the desk and 30 days on the phones. With a token from before a
deletion that it has forgotten, it raises `TokenExpired`.

**`get(id)`** returns the entry as it is now, or `None` when there is none.

**`kept(fields)`** returns these fields as the book would keep them, and writes nothing. The desk keeps all. The phones
keep the first 160 characters of `notes` and the first three of `phones`.

**`create(fields, changed=None)`** makes a new entry and returns it as it was kept. `changed` can say when each field was
edited. Without it, or for a field that isn't in it, the book takes the present time.

**`update(id, rev, fields, changed=None)`** writes the fields that are given and leaves the others. It returns the entry as
it was kept. `rev` is the revision that the caller has read.

**`delete(id, rev)`** deletes the entry.

`update` and `delete` raise `Locked` while somebody has the entry open, and `Stale` when the entry isn't at that revision
any more or was deleted. Both are in `bookbridge.books.errors`. Nothing was written then. `create` is never refused.

What a call returns is a copy. Changing it changes nothing in the book.
