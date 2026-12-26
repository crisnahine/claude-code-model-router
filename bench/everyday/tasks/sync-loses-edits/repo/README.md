# Bookbridge

The two address books of Hollinbeck Farm Vets and the sync between them. The desk's book is a file on the front desk's
computer. The vets' book is on a server that their phones use. Around 60 farms are in both.

Python 3.9 or later and the standard library alone.

    python3 -m bookbridge sync                     # what runs every night
    python3 -m bookbridge --data copy sync --dry   # try it on another folder, and save nothing
    python3 -m bookbridge show oakham              # an entry in both books
    python3 -m bookbridge cuts                     # what doesn't fit on a phone

`data/` is a copy from the evening of 27 November 2026, before that night's sync: the desk's book, the phones' book, the
state that the sync had saved, and its log.

| Where | What |
| :-- | :-- |
| `bookbridge/sync/` | The sync: `engine.py` goes through the pairs, and the others do one thing each |
| `bookbridge/books/` | The books, in memory, on disk and over HTTP |
| `bookbridge/tools/` | The other commands |
| `docs/sync.md` | The rules of the sync |
| `docs/books.md` | What a book can be asked, and what it answers |
| `docs/entries.md`, `night.md`, `tools.md` | Fields, the nightly run, the other commands |

Tests: `python3 -m unittest discover -s tests -t .`
