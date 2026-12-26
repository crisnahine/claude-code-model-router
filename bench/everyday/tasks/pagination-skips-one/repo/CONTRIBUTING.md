# Working on Slipway

- Python 3.9 and the standard library. The server is an old laptop under the stairs, and whoever looks after it should be able to copy a folder and be done.
- Lines have up to 140 characters. Names are words from [docs/yard.md](docs/yard.md).
- Values go into SQL as parameters. Names of columns come from `slipway/lists.py` or the code, never from a request.
- Money is cents, hours are quarters. No `float` but for showing hours.
- Our scripts read through the API like everybody else (`slipway/walk.py`). They don't get a way of their own into the database: what they find wrong is wrong for the web page too.
- The pages in `docs/` say what the server does. The web page and the bookkeeper's export are written after them by other people, so the code follows the pages and not the other way round.

## Tests

```bash
python3 -m unittest discover -s tests -t .
```

`tests/support.py` has a small yard that every test can start from. A test for something new goes into a file with a name that says what it is about.

## Releases

Nora makes one when there is something worth it, usually on a Friday after four. She writes `CHANGELOG.md` from the commits, sets the number in `slipway/__init__.py`, makes a backup and copies the folder; the database file stays as it is. The server is away for a few seconds, and the scripts try again.
