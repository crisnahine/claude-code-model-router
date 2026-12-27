# The files of a book

This is how they are today. Nobody but `lib/` reads them, so they may change.

| File | What it has |
| :-- | :-- |
| `entries/000023.json` | One thing that happened. The first one is 1, and each has the next number. |
| `summary.json` | What came out of the entries up to `through`. `tidy` writes it and removes these entries. |

An entry is one of

```json
{ "what": "ask", "mission": "tern", "day": "2026-12-03", "seconds": 120, "ref": "tern-0412" }
{ "what": "sent", "booking": 17, "seconds": 95 }
{ "what": "cancel", "booking": 17 }
```

`ref` is missing when there was none. The number of a booking is not the number of its entry: the first `ask` in the book is
booking 1, the second is booking 2, whatever lies between them.

A summary:

```json
{
  "through": 22,
  "bookings": [
    { "number": 1, "mission": "tern", "day": "2026-12-01", "seconds": 120, "state": "sent", "sent": 95, "ref": "tern-0410" },
    { "number": 2, "mission": "petrel", "day": "2026-12-01", "seconds": 60, "state": "asked" }
  ]
}
```

A command reads the summary and the entries after it, works out what is so, and writes one entry if it changes something.
