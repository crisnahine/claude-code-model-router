# The files of a book

This is how they are today. Nobody but `lib/` reads them, so they may change.

| File | What it has |
| :-- | :-- |
| `entries/000023.json` | One thing that happened. The first one is 1, and each has the next number. |
| `summaries/000022.json` | What came out of the entries up to 22. `tidy` writes it and removes these entries and older summaries. |
| `summary.json` | The same, written by versions before 2.4. It counts as long as there is nothing in `summaries/`. |
| `drafts/4711-3` | What program 4711 is just writing. `tidy` removes what programs have left that are no longer there. |

An entry is one of

```json
{ "what": "ask", "mission": "tern", "day": "2026-12-03", "seconds": 120, "ref": "tern-0412", "id": "0b8e..." }
{ "what": "sent", "booking": 17, "seconds": 95, "id": "77f1..." }
{ "what": "cancel", "booking": 17, "id": "c02a..." }
```

`ref` is missing when there was none, `id` in entries of versions before 2.4. The number of a booking is not the number of its
entry: the first `ask` in the book is booking 1, the second is booking 2, whatever lies between them.

A summary:

```json
{
  "through": 22,
  "bookings": [
    { "number": 1, "mission": "tern", "day": "2026-12-01", "seconds": 120, "state": "sent", "sent": 95, "ref": "tern-0410", "ids": ["0b8e...", "77f1..."] },
    { "number": 2, "mission": "petrel", "day": "2026-12-01", "seconds": 60, "state": "asked", "ids": ["91ac..."] }
  ]
}
```

A command reads the latest summary and the entries after it, works out what is so, and writes one entry if it changes something.

## Several programs at once

There is no lock, so nobody has to wait for a program that stands still or was ended.

- **No file ever changes, and each appears as a whole.** It's written in `drafts/` and then gets its name with a hard link, which
  fails when the name is taken.
- **Only one program gets the next number.** Whoever comes second reads the book again and decides anew.
- **Reading.** Entries are removed only when a later summary is there. So a command looks for the latest summary once more after it
  has read the entries, and begins again when there is a new one.
- **A program that stood still** may find a number free that was used and tidied away. So it looks for the latest summary after it has
  written its entry. When its number is in there and its `id` isn't, the entry is worth nothing, and it begins again.
- **A summary has the number of its last entry in its name**, so that a late `tidy` can't replace a newer one.
